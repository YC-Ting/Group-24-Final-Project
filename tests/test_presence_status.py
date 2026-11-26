import unittest
from datetime import datetime, timezone

from services.profile.presence_status import infer_activity, place_for_room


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
MONDAY_CLASS = datetime(2026, 11, 16, 1, 20, tzinfo=timezone.utc)  # 週一 09:20


class PresenceStatusTests(unittest.TestCase):
    def test_class_requires_matching_time_and_location(self):
        self.assertEqual(place_for_room(COURSE["course_classroom"], PLACES)["name"], "第二綜合大樓")
        self.assertEqual(infer_activity(24.79435, 120.99347, 20, [COURSE], PLACES, MONDAY_CLASS), "正在上資料結構課")
        self.assertEqual(infer_activity(24.793, 120.99347, 20, [COURSE], PLACES, MONDAY_CLASS), "在線")
        evening = datetime(2026, 11, 16, 12, 20, tzinfo=timezone.utc)
        self.assertEqual(infer_activity(24.79435, 120.99347, 20, [COURSE], PLACES, evening), "在線")

    def test_inside_the_classroom_building_counts_even_far_from_its_label(self):
        far_corner = (24.7951, 120.9925)
        self.assertEqual(infer_activity(*far_corner, 20, [COURSE], PLACES, MONDAY_CLASS), "在線")
        self.assertEqual(infer_activity(*far_corner, 20, [COURSE], PLACES, MONDAY_CLASS, building="第二綜合大樓"),
                         "正在上資料結構課")

    def test_library_dorm_and_inaccurate_gps(self):
        self.assertEqual(infer_activity(24.79535, 120.99462, 20, [], PLACES, MONDAY_CLASS), "在偷卷")
        self.assertEqual(infer_activity(24.79146, 120.99573, 20, [], PLACES, MONDAY_CLASS), "休息中")
        self.assertEqual(infer_activity(24.79535, 120.99462, 300, [], PLACES, MONDAY_CLASS), "在線")
        self.assertEqual(infer_activity(24.79535, 120.99462, None, [], PLACES, MONDAY_CLASS), "在線")

    def test_building_names_decide_dorm_and_library(self):
        anywhere = (24.80, 120.98)
        for dorm in ("義齋", "信齋B", "鴻齋"):
            self.assertEqual(infer_activity(*anywhere, 20, [], PLACES, MONDAY_CLASS, building=dorm), "休息中")
        self.assertEqual(infer_activity(*anywhere, 20, [], PLACES, MONDAY_CLASS, building="總圖書館"), "在偷卷")
        # 在其他建築裡，即使離宿舍標籤很近也不猜
        self.assertEqual(infer_activity(24.79146, 120.99573, 20, [], PLACES, MONDAY_CLASS, building="台達館"), "在線")

    def test_class_takes_priority_over_the_building_type(self):
        self.assertEqual(infer_activity(24.79435, 120.99347, 20, [COURSE], PLACES, MONDAY_CLASS, building="總圖書館"),
                         "正在上資料結構課")


if __name__ == "__main__":
    unittest.main()
