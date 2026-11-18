from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from services import presence_runtime as runtime


class PresenceRuntimeTests(unittest.TestCase):
    def test_online_publishes_once_and_invisible_deletes_location(self):
        state = {}
        fake_st = SimpleNamespace(
            user=SimpleNamespace(is_logged_in=True, email="person@example.com"),
            session_state=state,
            container=lambda **_kwargs: nullcontext(),
        )
        db = MagicMock()
        location = {"coords": {"latitude": 24.7953, "longitude": 120.9946, "accuracy": 18}}
        with (
            patch.object(runtime, "st", fake_st),
            patch.object(runtime, "_db", return_value=db),
            patch.object(runtime, "_profile_id", return_value="user-1"),
            patch.object(runtime, "_activity", return_value="📚 讀書"),
            patch.object(runtime, "st_autorefresh"),
            patch.object(runtime, "get_geolocation", return_value=location),
            patch.object(runtime.time, "time", return_value=300),
        ):
            runtime.track_presence()
            runtime.track_presence()
            self.assertEqual(db.table.return_value.upsert.call_count, 1)
            self.assertEqual(state["visible_activity"], "📚 讀書")

            state["share_mode"] = runtime.INVISIBLE
            runtime.track_presence()
            self.assertEqual(db.table.return_value.delete.call_count, 1)
            self.assertNotIn("last_gps", state)
            self.assertEqual(state["visible_activity"], runtime.INVISIBLE)


if __name__ == "__main__":
    unittest.main()
