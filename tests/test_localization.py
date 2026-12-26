import csv
import re
import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import Mock, patch

from react_app import server
from services import localization
from services.campus_map.campus_render import campus_scene
from services.schedules import schedule


COURSE = {
    "course_id": "11510TEST100", "course_name": "線性代數", "course_english_name": "Linear Algebra (School Title)",
    "course_teacher_name": "王老師", "course_teacher_english_name": "WANG, TEACHER",
    "course_classroom": "GEN II綜二201、DELTA台達103", "course_time": {"一": ["1", "2"]},
}


class LocalizationTests(unittest.TestCase):
    def test_catalogues_have_unique_keys_complete_languages_and_matching_placeholders(self):
        for filename in ("interface_messages.tsv", "place_messages.tsv", "course_messages.tsv"):
            with (localization.DATA / filename).open(encoding="utf-8", newline="") as source:
                rows = list(csv.DictReader(source, delimiter="\t"))
            self.assertFalse([key for key, count in Counter(row["zh-TW"] for row in rows).items() if count > 1], filename)
            for row in rows:
                for language in localization.LANGUAGES:
                    with self.subTest(file=filename, key=row["zh-TW"], language=language):
                        self.assertTrue(row[language].strip())
                        self.assertEqual(Counter(re.findall(r"\{\d+\}", row["zh-TW"])),
                                         Counter(re.findall(r"\{\d+\}", row[language])))

    def test_all_named_campus_labels_have_translations(self):
        for language in localization.LANGUAGES:
            catalogue = localization.messages(language)
            missing = {place["name"] for place in campus_scene()["labels"]
                       if re.search(r"[\u4e00-\u9fff]", place["name"]) and place["name"] not in catalogue}
            self.assertEqual(missing, set(), language)

    def test_own_id_is_distinct_from_the_other_persons_id(self):
        for language in localization.LANGUAGES:
            catalogue = localization.messages(language)
            self.assertNotEqual(catalogue["我的好友 ID"], catalogue["對方的好友 ID"])
        self.assertIn("ကိုယ်ပိုင်", localization.messages("my")["我的好友 ID"])

    def test_course_display_uses_local_translation_official_english_and_preserves_saved_fields(self):
        original = deepcopy(COURSE)
        for language, name in (("en", COURSE["course_english_name"]), ("my", "မျဉ်းဖြောင့်အက္ခရာသင်္ချာ"),
                               ("id", "Aljabar Linear"), ("zh-TW", "線性代數")):
            translated = localization.course_display(COURSE, language)
            self.assertEqual(translated["display_name"], name)
            self.assertEqual(translated["course_classroom"], COURSE["course_classroom"])
        self.assertEqual(COURSE, original)
        unknown = {**COURSE, "course_name": "特殊專題"}
        self.assertEqual(localization.course_display(unknown, "my")["display_name"], COURSE["course_english_name"])
        self.assertEqual(localization.course_display({**unknown, "course_english_name": ""}, "id")["display_name"], "特殊專題")

    def test_custom_courses_and_unknown_rooms_keep_the_original_text(self):
        custom = {**COURSE, "course_id": "custom-123", "course_classroom": "自訂教室甲", "course_name": "線性代數"}
        translated = localization.course_display(custom, "my")
        self.assertEqual(translated["display_name"], custom["course_name"])
        self.assertEqual(translated["display_teacher"], custom["course_teacher_name"])
        self.assertEqual(translated["display_classroom"], custom["course_classroom"])

    def test_classroom_translation_preserves_codes_and_multiple_rooms(self):
        self.assertEqual(localization.classroom_name(COURSE["course_classroom"], "en"),
                         "General Building II · 201 / Delta Building · 103")
        self.assertEqual(localization.classroom_name("LS II生二217、HSS人社C522", "id"),
                         "Gedung Ilmu Hayati II · 217 / Gedung Humaniora dan Ilmu Sosial · C522")
        self.assertEqual(localization.classroom_name("SINICA中  研院", "en"), "Academia Sinica")
        self.assertEqual(localization.classroom_name("LS II生二講堂", "en"), "Life Science Building II · Lecture Hall")
        self.assertEqual(localization.classroom_name("Nanda南大N101", "id"), "Kampus Nanda · N101")
        self.assertEqual(localization.classroom_name("GEN II綜二未知地點", "en"), "GEN II綜二未知地點")
        self.assertEqual(localization.classroom_name(COURSE["course_classroom"], "invalid"), COURSE["course_classroom"])

    def test_teacher_english_names_fall_back_per_person(self):
        raw = "王小明\tWANG, MING\n李大華\t\n"
        self.assertEqual(schedule.get_teachers(raw), "王小明、李大華")
        self.assertEqual(schedule.get_teachers(raw, english=True), "WANG, MING, 李大華")

    def test_search_accepts_translated_titles_and_both_original_languages(self):
        courses = {"course": localization.course_display(COURSE, "id")}
        for term in ("Aljabar", "線性", "Linear"):
            self.assertEqual(len(schedule.search_courses(courses, term)), 1)

    def test_api_uses_the_same_titles_for_search_own_friend_and_agenda(self):
        calendar = Mock()
        calendar.events.return_value = []
        with patch.object(server, "selected_courses", return_value=([], {}, [COURSE])), \
                patch.object(server.schedule, "load_courses", return_value={COURSE["course_id"]: COURSE}), \
                patch.object(server.campus_profiles, "friend_schedule", return_value=[COURSE]):
            for language in ("en", "my", "id", "zh-TW"):
                expected = localization.course_display(COURSE, language)
                params = {"lang": language, "layout": "1", "id": "friend", "q": "線性", "week": "2026-11-23"}
                responses = {action: server.read_action(action, params, None, "user", "me", calendar, None)
                             for action in ("schedule", "friend-schedule", "courses", "agenda")}
                for action in ("schedule", "friend-schedule"):
                    course = responses[action]["courses"][0]
                    self.assertEqual(course.get("display_name", course["course_name"]), expected["display_name"])
                course = responses["courses"][0]
                self.assertEqual(course.get("display_name", course["course_name"]), expected["display_name"])
                block = responses["agenda"]["layout"]["days"]["2026-11-23"][0]
                self.assertEqual(block["title"], expected["display_name"])
                self.assertEqual(block["detail"], expected["display_classroom"])

    def test_automatic_activity_uses_local_course_title_and_keeps_custom_status(self):
        with patch.object(schedule, "load_courses", return_value={"course": COURSE}):
            self.assertEqual(localization.activity_display("正在上線性代數課", "id"), "Sedang kuliah: Aljabar Linear")
            self.assertEqual(localization.activity_display("自己的狀態", "id"), "自己的狀態")
            self.assertEqual(localization.activity_display("正在上線性代數課", "en"),
                             "In class: " + COURSE["course_english_name"])


if __name__ == "__main__":
    unittest.main()
