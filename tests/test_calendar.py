import unittest
from unittest.mock import MagicMock, patch
from datetime import date

from services.schedules.calendar_model import Block, class_blocks, common_free, event_blocks, layout_blocks, week_start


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


class GroupInviteTests(unittest.TestCase):
    def store(self, members):
        from services.schedules.calendar_store import CalendarStore
        store = CalendarStore(MagicMock(), "host")
        patch.object(store, "_group", return_value=({"owner_id": "host"}, members)).start()
        patch("services.schedules.calendar_store.friend_connections", return_value=({"a", "b"}, set(), set())).start()
        self.addCleanup(patch.stopall)
        return store

    def test_already_invited_friends_are_skipped_instead_of_failing(self):
        store = self.store([{"profile_id": "a", "status": "pending"}])
        store.invite("g", ["a", "b"])
        rows = store.db.table.return_value.upsert.call_args.args[0]
        self.assertEqual(rows, [{"group_id": "g", "profile_id": "b"}])

    def test_inviting_only_existing_members_does_nothing(self):
        store = self.store([{"profile_id": "a", "status": "pending"}])
        store.invite("g", ["a"])
        store.db.table.return_value.upsert.assert_not_called()

    def test_declined_friends_can_be_invited_again(self):
        store = self.store([{"profile_id": "a", "status": "declined"}])
        store.invite("g", ["a"])
        store.db.table.return_value.update.assert_called_with({"status": "pending"})
        store.db.table.return_value.upsert.assert_not_called()

    def test_consecutive_periods_block_the_break_between_them(self):
        course = {"course_id": "11510 EXAMPLE", "course_name": "Test", "course_time": {"M": ["1", "2", "3"]}}
        blocks = class_blocks(date(2026, 11, 23), [course], merge_consecutive=True)
        self.assertEqual([(b.start, b.end) for b in blocks], [(480, 660)])
        self.assertEqual([(b.start, b.end) for b in common_free(blocks, 480, 720)], [(660, 720)])

    def test_back_to_back_classes_of_different_courses_leave_no_break(self):
        from services.schedules.calendar_model import bridge_class_breaks
        first = {"course_id": "11510 A", "course_name": "A", "course_time": {"M": ["1", "2"]}}
        second = {"course_id": "11510 B", "course_name": "B", "course_time": {"M": ["3"]}}
        later = {"course_id": "11510 C", "course_name": "C", "course_time": {"M": ["5"]}}
        blocks = class_blocks(date(2026, 11, 23), [first, second, later], merge_consecutive=True)
        merged = bridge_class_breaks(blocks)
        # 1-2 節（08:00-09:50）與第 3 節（10:10-11:00）之間 20 分鐘下課併起來；第 4、n 節空著，第 5 節另外一段
        self.assertEqual([(b.start, b.end) for b in merged], [(480, 660), (800, 850)])

    def test_cannot_invite_someone_who_is_not_a_friend(self):
        store = self.store([])
        with self.assertRaises(ValueError):
            store.invite("g", ["stranger"])
