import unittest
from datetime import datetime, timezone

from services.presence_status import infer_activity, place_for_room


PLACES = [
    {"name": "第二綜合大樓", "kind": "building", "lat": 24.7943533, "lon": 120.9934687},
    {"name": "總圖書館", "kind": "library", "lat": 24.7953549, "lon": 120.9946163},
    {"name": "學生宿舍", "kind": "dorm", "lat": 24.7914583, "lon": 120.9957335},
]
COURSE = {
    "course_name": "資料結構",
    "course_classroom": "GEN II綜二201",
    "course_time": {"一": ["2", "3"]},
}


class PresenceStatusTests(unittest.TestCase):
    def test_class_requires_matching_time_and_location(self):
        monday = datetime(2026, 11, 16, 1, 20, tzinfo=timezone.utc)
        self.assertEqual(place_for_room(COURSE["course_classroom"], PLACES)["name"], "第二綜合大樓")
        self.assertEqual(
            infer_activity(24.79435, 120.99347, 20, [COURSE], PLACES, monday),
            "📖 正在上資料結構課",
        )
        self.assertEqual(infer_activity(24.793, 120.99347, 20, [COURSE], PLACES, monday), "在線")
        evening = datetime(2026, 11, 16, 12, 20, tzinfo=timezone.utc)
        self.assertEqual(infer_activity(24.79435, 120.99347, 20, [COURSE], PLACES, evening), "在線")

    def test_library_dorm_and_inaccurate_gps(self):
        now = datetime(2026, 11, 16, 1, 20, tzinfo=timezone.utc)
        self.assertEqual(infer_activity(24.79535, 120.99462, 20, [], PLACES, now), "📚 讀書")
        self.assertEqual(infer_activity(24.79146, 120.99573, 20, [], PLACES, now), "😴 休息")
        self.assertEqual(infer_activity(24.79535, 120.99462, 300, [], PLACES, now), "在線")
        self.assertEqual(infer_activity(24.79535, 120.99462, None, [], PLACES, now), "在線")


if __name__ == "__main__":
    unittest.main()
