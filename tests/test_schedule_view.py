import unittest
from datetime import date

from services.schedules.calendar_model import Block, event_blocks
from services.schedules.schedule_view import course_search_view, timetable_view, week_layout, week_window


class ScheduleViewTests(unittest.TestCase):
    def test_contiguous_slots_overlap_and_show_weekends(self):
        courses = [
            {"course_id": "first", "course_time": {"一": ["2", "1", "2", "4"], "日": ["d"]}},
            {"course_id": "second", "course_time": {"一": ["2", "3"]}},
        ]
        view = timetable_view(courses)
        monday = view["grid"]["一"]
        self.assertEqual([(item["start"], item["end"], item["lane"], item["lanes"]) for item in monday],
                         [(0, 2, 0, 2), (1, 3, 1, 2), (3, 4, 0, 1)])
        self.assertEqual(view["grid"]["日"][0]["time"], "21:30–22:20")
        self.assertTrue(view["has_weekend"])
        self.assertEqual(view["courses"], course_search_view(courses))
        self.assertNotIn("display_times", courses[0])

    def test_calendar_preserves_all_day_and_cross_midnight_events(self):
        start, next_day = date(2026, 11, 23), date(2026, 11, 24)
        item = {"id": "night", "title": "Practice", "recurrence": "once", "event_date": start.isoformat(),
                "repeat_until": None, "start_minute": 23 * 60, "end_minute": 25 * 60}
        days = {
            start: [Block(0, 1440, "All day"), *event_blocks(start, [item])],
            next_day: list(event_blocks(next_day, [item])),
        }
        self.assertEqual(week_window(days), (0, 1440))
        view = week_layout(days, *week_window(days))["days"]
        self.assertEqual([(block["start"], block["end"]) for block in view[str(start)]], [(1380, 1440)])
        self.assertEqual(view[str(next_day)][0]["event_id"], "night")
        self.assertEqual(view[str(next_day)][0]["end"], 60)

    def test_availability_clips_intervals_and_can_expand_to_full_day(self):
        day = "2026-11-23"
        free = {day: [Block(0, 600, kind="free"), Block(1200, 1440, kind="free")]}
        normal = week_layout(free, 480, 1320, availability=True)
        full = week_layout(free, 0, 1440, availability=True)
        self.assertEqual([(item["start"], item["end"]) for item in normal["days"][day]], [(480, 600), (1200, 1320)])
        self.assertEqual([(item["start"], item["end"]) for item in full["days"][day]], [(0, 600), (1200, 1440)])

    def test_calendar_does_not_merge_ambiguous_courses(self):
        blocks = [Block(480, 530, "Course", "course", "A"), Block(480, 530, "Course", "course", "A"),
                  Block(540, 590, "Course", "course", "A")]
        day = "2026-11-23"
        layout = week_layout({day: blocks}, 420, 1380)
        self.assertEqual(len(layout["days"][day]), 3)
