"""課程資料解析、搜尋、衝堂與課表格線的測試。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.schedules import schedule
from services.schedules.schedule import (
    build_grid_data, find_conflicts, get_teachers, parse_schedule, search_courses, total_credits,
)


def course(code, name, slots, credits="3", english=""):
    return {
        "course_id": code, "course_name": name, "course_english_name": english or name,
        "course_credits": credits, "course_teacher_name": "", "course_classroom": "", "course_time": slots,
    }


class ParseScheduleTests(unittest.TestCase):
    def test_single_room_and_periods(self):
        room, slots = parse_schedule("綜二 101\tM3M4R2")
        self.assertEqual(room, "綜二 101")
        self.assertEqual(slots, {"一": ["3", "4"], "四": ["2"]})

    def test_multiple_rooms_are_joined_without_duplicates(self):
        raw = "資電 326\tT5T6\n資電 326\tF7\n台達 105\tW1"
        room, slots = parse_schedule(raw)
        self.assertEqual(room, "資電 326、台達 105")
        self.assertEqual(slots, {"二": ["5", "6"], "五": ["7"], "三": ["1"]})

    def test_letter_periods_and_blank_lines(self):
        room, slots = parse_schedule("\n人社 C310\tRaRbRn\n\n")
        self.assertEqual(room, "人社 C310")
        self.assertEqual(slots, {"四": ["a", "b", "n"]})

    def test_line_without_time_keeps_room_only(self):
        room, slots = parse_schedule("線上課程")
        self.assertEqual(room, "線上課程")
        self.assertEqual(slots, {})

    def test_weekend_days_are_mapped(self):
        _, slots = parse_schedule("體育館\tS1U2")
        self.assertEqual(slots, {"六": ["1"], "日": ["2"]})


class TeacherTests(unittest.TestCase):
    def test_teachers_take_the_first_column_of_each_line(self):
        self.assertEqual(get_teachers("王小明\tWANG\n李大華\tLEE\n"), "王小明、李大華")

    def test_blank_input_gives_empty_string(self):
        self.assertEqual(get_teachers("\n \n"), "")


class LoadCoursesTests(unittest.TestCase):
    def write(self, rows):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "courses.json"
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        return path

    def row(self, code, name, cancelled=""):
        return {"科號": code, "課程中文名稱": name, "課程英文名稱": "Course " + code, "學分數": "3",
                "授課教師": "王老師\tWang", "教室與上課時間": "綜二 101\tM1M2", "停開註記": cancelled}

    def test_cancelled_courses_are_skipped_and_fields_are_cleaned(self):
        path = self.write([self.row("A", "微積分"), self.row("B", "停開課", cancelled="停開")])
        with patch.object(schedule, "COURSE_FILE", path):
            courses = schedule.load_courses()
        self.assertEqual(list(courses), ["A"])
        self.assertEqual(courses["A"]["course_teacher_name"], "王老師")
        self.assertEqual(courses["A"]["course_classroom"], "綜二 101")
        self.assertEqual(courses["A"]["course_time"], {"一": ["1", "2"]})

    def test_refreshed_file_is_read_again(self):
        path = self.write([self.row("A", "微積分")])
        with patch.object(schedule, "COURSE_FILE", path):
            self.assertEqual(list(schedule.load_courses()), ["A"])
            path.write_text(json.dumps([self.row("A", "微積分"), self.row("C", "物理")], ensure_ascii=False),
                            encoding="utf-8")
            self.assertEqual(sorted(schedule.load_courses()), ["A", "C"])


class SearchTests(unittest.TestCase):
    courses = {
        "A": course("A", "微積分一", {}, english="Calculus I"),
        "B": course("B", "普通物理", {}, english="General Physics"),
    }

    def test_matches_chinese_and_english_case_insensitively(self):
        self.assertEqual([c["course_id"] for c in search_courses(self.courses, "微積分")], ["A"])
        self.assertEqual([c["course_id"] for c in search_courses(self.courses, "  PHYSICS ")], ["B"])

    def test_empty_keyword_returns_nothing(self):
        self.assertEqual(search_courses(self.courses, "   "), [])


class ConflictTests(unittest.TestCase):
    courses = {
        "new": course("new", "程式設計", {"一": ["3", "4"], "三": ["1"]}),
        "calc": course("calc", "微積分", {"一": ["4"]}),
        "eng": course("eng", "英文", {"二": ["3"]}),
        "phy": course("phy", "物理", {"三": ["1", "2"]}),
    }

    def test_lists_every_overlapping_course(self):
        self.assertEqual(find_conflicts("new", ["calc", "eng", "phy"], self.courses), ["微積分", "物理"])

    def test_same_period_on_another_day_is_not_a_conflict(self):
        self.assertEqual(find_conflicts("new", ["eng"], self.courses), [])


class GridTests(unittest.TestCase):
    def test_grid_covers_up_to_the_latest_day_and_period(self):
        courses = {"a": course("a", "A", {"三": ["2", "n"]}), "b": course("b", "B", {"一": ["1"]})}
        days, periods = build_grid_data(["a", "b"], courses)
        self.assertEqual(days, ["一", "二", "三"])
        self.assertEqual(periods, ["1", "2", "3", "4", "n"])

    def test_empty_schedule_gives_empty_grid(self):
        self.assertEqual(build_grid_data([], {}), ([], []))

    def test_total_credits_handles_halves_and_blanks(self):
        courses = {"a": course("a", "A", {}, credits="3"), "b": course("b", "B", {}, credits="0.5"),
                   "c": course("c", "C", {}, credits="")}
        self.assertEqual(total_credits(["a", "b", "c"], courses), 3.5)

    def test_period_times_cover_every_period(self):
        self.assertEqual(list(schedule.PERIOD_TIMES), schedule.PERIOD_ORDER)


if __name__ == "__main__":
    unittest.main()
