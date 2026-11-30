import base64
from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from services import campus_profiles as profiles


class CampusProfilesTests(unittest.TestCase):
    def test_only_two_way_connections_count_as_friends(self):
        db = MagicMock()
        query = db.table.return_value.select.return_value.eq.return_value
        query.execute.side_effect = [
            SimpleNamespace(data=[{"friend_id": "friend"}, {"friend_id": "outgoing"}]),
            SimpleNamespace(data=[{"user_id": "friend"}, {"user_id": "incoming"}]),
        ]
        self.assertEqual(profiles.friend_connections(db, "me"), ({"friend"}, {"incoming"}, {"outgoing"}))

    def test_schedule_data_is_scoped_to_confirmed_friends_who_opt_in(self):
        db = MagicMock()
        query = db.table.return_value.select.return_value.eq.return_value
        with patch.object(profiles, "friend_connections", return_value=({"friend"}, {"pending"}, set())), \
             patch.object(profiles.user_store, "load") as load, \
             patch.object(profiles.schedule, "load_courses", return_value={"101": {"course_name": "課程"}}):
            self.assertIsNone(profiles.friend_schedule(db, "me", "pending"))
            db.table.assert_not_called()
            query.execute.return_value = SimpleNamespace(data=[{"email": "friend@example.com", "share_schedule": False}])
            self.assertIsNone(profiles.friend_schedule(db, "me", "friend"))
            load.assert_not_called()
            query.execute.return_value.data[0]["share_schedule"] = True
            load.return_value = (["101", "deleted"], {})
            self.assertEqual(profiles.friend_schedule(db, "me", "friend"), [{"course_name": "課程"}])

    def test_uploaded_image_is_reencoded_and_invalid_images_rejected(self):
        source = BytesIO()
        Image.new("RGB", (120, 100), "purple").save(source, format="PNG")
        uri = profiles.avatar_from_upload(source.getvalue())
        self.assertEqual(uri, profiles.safe_avatar(uri))
        with Image.open(BytesIO(base64.b64decode(uri[len(profiles.AVATAR_PREFIX):]))) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (96, 96)))
        with self.assertRaises(ValueError):
            profiles.avatar_from_upload(b"<svg></svg>")


class FriendIdTests(unittest.TestCase):
    def _db_holding(self, rows):
        db = MagicMock()
        db.table.return_value.select.return_value.ilike.return_value.execute.return_value = SimpleNamespace(data=rows)
        return db

    def test_letters_and_digits_are_accepted_and_upper_cased(self):
        self.assertEqual(profiles.normalize_friend_id("  abc123  "), "ABC123")

    def test_underscores_and_other_characters_are_rejected(self):
        for value in ("ab_cd", "abc-1", "ab cd", "好友id", "ab", "a" * 21):
            with self.subTest(value=value), self.assertRaises(ValueError):
                profiles.normalize_friend_id(value)

    def test_unused_friend_id_is_available(self):
        profiles.ensure_friend_id_available(self._db_holding([]), "ABC123", owner_id="me")

    def test_friend_id_held_by_another_profile_is_rejected(self):
        db = self._db_holding([{"id": "other", "friend_code": "abc123"}])
        with self.assertRaises(ValueError):
            profiles.ensure_friend_id_available(db, "ABC123", owner_id="me")

    def test_keeping_your_own_friend_id_is_allowed(self):
        db = self._db_holding([{"id": "me", "friend_code": "ABC123"}])
        profiles.ensure_friend_id_available(db, "ABC123", owner_id="me")

    def test_similar_codes_returned_by_the_database_do_not_block(self):
        db = self._db_holding([{"id": "other", "friend_code": "ABC124"}])
        profiles.ensure_friend_id_available(db, "ABC123", owner_id="me")


if __name__ == "__main__":
    unittest.main()
