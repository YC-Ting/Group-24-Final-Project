"""學校沒公布時間的課（例如大一體育）可以自己設定上課時間。"""

import unittest
from unittest.mock import MagicMock, patch

from react_app import server

PE = {"course_id": "11510PE  111001", "course_name": "大一體育", "course_classroom": "",
      "course_credits": "0", "course_time": {}}


class CourseTimeTests(unittest.TestCase):
    def run_action(self, body, ids=("11510PE  111001",), custom=None):
        custom = {} if custom is None else custom
        with patch.object(server, "selected_courses", return_value=(list(ids), custom, [])), \
             patch.object(server.schedule, "load_courses", return_value={PE["course_id"]: PE}), \
             patch.object(server.user_store, "save") as save:
            server.write_action("course-time", body, MagicMock(), "me@example.com", {"id": "p1"},
                                MagicMock(), MagicMock())
        return save

    def test_saves_the_time_as_a_personal_override(self):
        save = self.run_action({"id": PE["course_id"], "room": "體育館", "slots": {"三": ["7", "8"], "五": []}})
        email, ids, custom, _ = save.call_args.args
        course = custom[PE["course_id"]]
        self.assertEqual(course["course_time"], {"三": ["7", "8"]})
        self.assertEqual((course["course_name"], course["course_classroom"]), ("大一體育", "體育館"))
        self.assertTrue(course["time_set_by_user"])
        self.assertEqual(ids, [PE["course_id"]])

    def test_only_courses_already_in_the_timetable(self):
        with self.assertRaises(ValueError):
            self.run_action({"id": PE["course_id"], "slots": {"三": ["7"]}}, ids=())

    def test_rejects_unknown_periods(self):
        with self.assertRaises(ValueError):
            self.run_action({"id": PE["course_id"], "slots": {"三": ["99"]}})

    def test_clear_removes_selected_and_custom_courses(self):
        db = MagicMock()
        with patch.object(server.user_store, "save") as save:
            server.write_action("course-clear", {}, db, "me@example.com", {"id": "p1"},
                                MagicMock(), MagicMock())
        save.assert_called_once_with("me@example.com", [], {}, db)


if __name__ == "__main__":
    unittest.main()
