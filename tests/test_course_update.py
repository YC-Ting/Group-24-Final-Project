import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from services.schedules import schedule, update_course


def course(name):
    return {"科號": "11510 CS 100", "課程中文名稱": name, "課程英文名稱": "Programming",
            "學分數": "3", "停開註記": "", "教室與上課時間": "資電館\tM1M2", "授課教師": "老師"}


class CourseUpdateTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.path = folder / "courses.json"
        self.state = folder / "request.json"
        self.enterContext(patch.object(update_course, "COURSE_FILE", self.path))
        self.enterContext(patch.object(update_course, "REQUEST_DATA", self.state))
        self.enterContext(patch.object(schedule, "COURSE_FILE", self.path))
        self.clock = self.enterContext(patch.object(update_course.time, "time", return_value=200000))
        self.download = self.enterContext(patch.object(update_course.requests, "get"))
        self.path.write_text(json.dumps([course("現有課程")]), encoding="utf-8")

    def test_bad_school_response_keeps_the_last_catalogue_and_backs_off(self):
        before = self.path.read_bytes()
        self.download.return_value = Mock(status_code=200, headers={"Last-Modified": "new"}, content=b"[{}]")
        self.assertFalse(update_course.update())
        self.assertEqual(self.path.read_bytes(), before)
        self.clock.return_value += 3599
        self.assertFalse(update_course.update())
        self.assertEqual(self.download.call_count, 1)

    def test_valid_refresh_writes_utf8_and_invalidates_the_course_cache(self):
        self.assertEqual(schedule.load_courses()["11510 CS 100"]["course_name"], "現有課程")
        new = course("新學期課程")
        self.download.return_value = Mock(status_code=200, headers={"Last-Modified": "new"},
                                          content=json.dumps([new]).encode())
        self.assertTrue(update_course.update())
        self.assertIn("新學期課程".encode(), self.path.read_bytes())
        self.assertEqual(json.loads(self.path.read_bytes()), [new])
        self.assertEqual(schedule.load_courses()["11510 CS 100"]["course_name"], "新學期課程")
        self.assertEqual({self.path, self.state}, set(self.path.parent.iterdir()))

        self.clock.return_value += 86400
        self.download.return_value = Mock(status_code=304, headers={}, content=b"")
        self.assertFalse(update_course.update())
        self.assertEqual(self.download.call_args.kwargs["headers"], {"If-Modified-Since": "new"})
        self.assertEqual(json.loads(self.path.read_bytes()), [new])
