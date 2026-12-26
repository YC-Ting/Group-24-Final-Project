"""好友關掉 App 後，地圖保留最後位置並回報距今多久。"""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from react_app import server


NOW = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)


class SecondsSinceTests(unittest.TestCase):
    def test_reads_supabase_timestamps(self):
        self.assertEqual(server.seconds_since("2026-11-24T11:45:00+00:00", NOW), 900)
        self.assertEqual(server.seconds_since("2026-11-24T11:59:30Z", NOW), 30)
        self.assertEqual(server.seconds_since("2026-11-23T12:00:00", NOW), 86400)

    def test_future_or_unreadable_times_count_as_just_now(self):
        self.assertEqual(server.seconds_since("2026-11-24T12:05:00+00:00", NOW), 0)
        self.assertEqual(server.seconds_since("not a time", NOW), 0)
        self.assertEqual(server.seconds_since(None, NOW), 0)


class MapPeopleTests(unittest.TestCase):
    def test_old_positions_stay_on_the_map_with_their_age(self):
        db = MagicMock()
        old = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        query = db.table.return_value.select.return_value.in_.return_value
        query.execute.return_value = SimpleNamespace(data=[
            {"user_id": "f1", "lat": 24.79, "lon": 120.99, "activity": "在偷卷", "updated_at": old}])
        with patch.object(server.campus_profiles, "friend_connections", return_value=({"f1"}, set(), set())), \
             patch.object(server.campus_profiles, "profiles_by_id", return_value={
                 "f1": {"name": "小華", "department": "電機工程學系", "share_schedule": True}}), \
             patch.object(server, "building_at", return_value=None):
            people = server.map_people(db, "me")
        # 不再用「一分鐘內」過濾掉關掉 App 的好友
        query.gte.assert_not_called()
        self.assertEqual(len(people), 1)
        self.assertGreaterEqual(people[0]["age"], 3 * 3600 - 5)
        self.assertEqual(people[0]["activity"], "在偷卷")
        # 地圖上的迷你個人檔案要用到
        self.assertEqual(people[0]["department"], "電機工程學系")
        self.assertIs(people[0]["share_schedule"], True)


if __name__ == "__main__":
    unittest.main()
