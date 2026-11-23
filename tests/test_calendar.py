import unittest
from datetime import date

from services.calendar_model import Block, class_blocks, common_free, event_blocks, layout_blocks, week_start


class CalendarTests(unittest.TestCase):
    def test_shared_free_time_subtracts_overlapping_intervals_and_clips_to_view(self):
        busy = [Block(690, 780), Block(470, 510), Block(600, 720), Block(820, 900), Block(900, 1200)]
        self.assertEqual([(b.start, b.end) for b in common_free(busy, 480, 1000)], [(510, 600), (780, 820)])
        self.assertEqual(common_free([Block(0, 1440)], 480, 1320), [])

    def test_overnight_biweekly_event_carries_over_after_last_occurrence(self):
        event = {"event_date": "2026-11-02", "start_minute": 1380, "end_minute": 1500,
                 "recurrence": "biweekly", "repeat_until": "2026-11-16", "title": "Night event"}
        self.assertEqual(list(event_blocks(date(2026, 11, 9), [event])), [])
        self.assertEqual(list(event_blocks(date(2026, 11, 16), [event])), [Block(1380, 1440, "Night event", "recurring")])
        self.assertEqual(list(event_blocks(date(2026, 11, 17), [event])), [Block(0, 60, "Night event", "recurring")])
        self.assertEqual(list(event_blocks(date(2026, 11, 30), [event])), [])

    def test_own_event_blocks_carry_their_id_for_editing(self):
        event = {"id": 42, "event_date": "2026-11-16", "start_minute": 600, "end_minute": 660,
                 "recurrence": "once", "repeat_until": None, "title": "Meeting"}
        self.assertEqual([block.event_id for block in event_blocks(date(2026, 11, 16), [event])], ["42"])

    def test_monthly_event_keeps_original_day(self):
        event = {"event_date": "2026-01-31", "start_minute": 0, "end_minute": 1440,
                 "recurrence": "monthly", "repeat_until": None}
        self.assertEqual(list(event_blocks(date(2026, 2, 28), [event])), [])
        self.assertEqual(list(event_blocks(date(2026, 3, 31), [event])), [Block(0, 1440, kind="recurring")])

    def test_class_slots_skip_holidays_and_out_of_term_dates(self):
        course = {"course_id": "11510 EXAMPLE", "course_name": "Test", "course_time": {"M": ["1", "1", "2"]}}
        blocks = class_blocks(date(2026, 11, 23), [course])
        self.assertEqual([(b.start, b.end) for b in blocks], [(480, 530), (540, 590)])
        self.assertEqual(class_blocks(date(2026, 9, 28), [course]), [])
        self.assertEqual(class_blocks(date(2026, 12, 21), [course]), [])
        self.assertEqual(week_start(date(2026, 11, 29)), date(2026, 11, 23))

    def test_layout_resets_lanes_after_overlap(self):
        a, b, c = Block(60, 90), Block(75, 85), Block(90, 120)
        self.assertEqual(list(layout_blocks([c, b, a])), [(a, 0, 2), (b, 1, 2), (c, 0, 1)])
