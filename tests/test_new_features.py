"""收據掃描、校園探索打卡、行事曆匯出的測試。"""

import base64
import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from services import achievements, einvoice, ical, receipt_scan
from services.calendar_model import TEACHING_TERMS, class_intervals

# 77 個固定字元：字軌、民國日期、隨機碼、未稅 0x64=100、含稅 0x69=105、買方、賣方、24 字加密資訊
FIXED = "AB12345678" "1151209" "1234" "00000064" "00000069" "00000000" "12345678" "ydXZt4LAN1UHN/j1juVcRA=="
LEFT = FIXED + ":**********:2:3:1:拿鐵:1:65:可頌:1:30"
RIGHT = "**:蛋塔:1:10"


class EInvoiceTests(unittest.TestCase):
    def test_fixed_part_is_read_by_position(self):
        self.assertEqual(len(FIXED), 77)
        invoice = einvoice.parse_left(LEFT)
        self.assertEqual((invoice.number, invoice.issued_on, invoice.random_code), ("AB12345678", date(2026, 12, 9), "1234"))
        self.assertEqual((invoice.sales_amount, invoice.total_amount, invoice.seller_id), (100, 105, "12345678"))
        self.assertEqual(invoice.items, [("拿鐵", 1.0, 65.0), ("可頌", 1.0, 30.0)])

    def test_right_code_adds_items_in_any_scan_order(self):
        invoice = einvoice.parse_codes([RIGHT, LEFT])
        self.assertEqual([item[0] for item in invoice.items], ["拿鐵", "可頌", "蛋塔"])
        draft = einvoice.expense_draft(invoice)
        self.assertEqual(draft, {"title": "拿鐵", "item_count": 3, "invoice": "AB-12345678", "amount": "105",
                                 "date": "2026-12-09", "source": "qr"})

    def test_base64_item_names(self):
        name = base64.b64encode("珍珠奶茶".encode()).decode()
        invoice = einvoice.parse_left(FIXED + f":**********:1:1:2:{name}:2:60")
        self.assertEqual(invoice.items, [("珍珠奶茶", 2.0, 60.0)])

    def test_codes_without_items_and_other_qr_codes(self):
        self.assertEqual(einvoice.parse_left(FIXED).items, [])
        self.assertEqual(einvoice.expense_draft(einvoice.parse_left(FIXED))["title"], "")
        for text in ("https://example.com", "", RIGHT, "AB12345678" "1151332" + FIXED[17:]):
            self.assertIsNone(einvoice.parse_codes([text]))


class ReceiptScanTests(unittest.TestCase):
    def test_codes_from_the_phone_are_used_first(self):
        self.assertEqual(receipt_scan.scan([LEFT], None, date(2026, 12, 9))["amount"], "105")
        with self.assertRaises(ValueError):
            receipt_scan.scan(["hello"], None, date(2026, 12, 9))

    def test_qr_code_in_a_photo(self):
        try:
            import cv2
            import numpy as np
        except ImportError:
            self.skipTest("OpenCV is not installed")
        qr = cv2.QRCodeEncoder.create().encode(LEFT)
        image = np.pad(cv2.resize(qr, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST), 80, constant_values=255)
        ok, png = cv2.imencode(".png", image)
        self.assertTrue(ok)
        draft = receipt_scan.scan([], png.tobytes(), date(2026, 12, 9))
        self.assertEqual((draft["title"], draft["amount"], draft["source"]), ("拿鐵", "105", "qr"))

    def test_photo_without_invoice_needs_ai_key(self):
        with patch.object(receipt_scan, "qr_codes", return_value=[]), patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ValueError, "手動輸入"):
                receipt_scan.scan([], b"photo", date(2026, 12, 9))

    def test_ai_scans_have_daily_limits(self):
        today = date(2026, 12, 9)
        with patch.object(receipt_scan, "_ai_usage", {}), patch.object(receipt_scan, "AI_DAILY_LIMIT", 2), \
                patch.object(receipt_scan, "AI_SITE_DAILY_LIMIT", 3):
            receipt_scan.claim_ai_use("a", today)
            receipt_scan.claim_ai_use("a", today)
            with self.assertRaisesRegex(ValueError, "次數已用完"):
                receipt_scan.claim_ai_use("a", today)
            receipt_scan.claim_ai_use("b", today)
            with self.assertRaisesRegex(ValueError, "太多人使用"):
                receipt_scan.claim_ai_use("c", today)
            # 隔天重新計算
            receipt_scan.claim_ai_use("a", date(2026, 12, 10))

    def test_qr_scans_do_not_use_ai_quota(self):
        with patch.object(receipt_scan, "_ai_usage", {}) as usage, patch.object(receipt_scan, "AI_DAILY_LIMIT", 0):
            self.assertEqual(receipt_scan.scan([LEFT], None, date(2026, 12, 9), "a")["amount"], "105")
            with patch.object(receipt_scan, "qr_codes", return_value=[]), \
                    patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"}), \
                    patch.object(receipt_scan, "read_with_ai") as ai:
                with self.assertRaisesRegex(ValueError, "次數已用完"):
                    receipt_scan.scan([], b"photo", date(2026, 12, 9), "a")
                ai.assert_not_called()
            self.assertEqual(usage, {})

    def test_ai_answer_is_checked_before_filling_the_form(self):
        client = Mock()
        client.post.return_value.json.return_value = {"content": [{"type": "text", "text":
            'Sure: {"title": "早餐", "amount": 85, "date": "2026-12-08", "item_count": 2}'}]}
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"}):
            draft = receipt_scan.read_with_ai(b"\xff\xd8photo", date(2026, 12, 9), client)
        self.assertEqual(draft, {"title": "早餐", "item_count": 2, "invoice": "", "date": "2026-12-08",
                                 "amount": "85", "source": "ai"})
        sent = client.post.call_args.kwargs["json"]["messages"][0]["content"][0]["source"]
        self.assertEqual(sent["media_type"], "image/jpeg")
        today = date(2026, 12, 9)
        odd = receipt_scan.clean_ai_result({"title": "x", "amount": -3, "date": "1999-01-01"}, today)
        self.assertEqual((odd["amount"], odd["date"]), ("", "2026-12-09"))
        with self.assertRaises(ValueError):
            receipt_scan.clean_ai_result({"error": "not a receipt"}, today)


class AchievementTests(unittest.TestCase):
    def test_levels_grow_slower(self):
        self.assertEqual(achievements.level_for(0), (1, 0, 100))
        self.assertEqual(achievements.level_for(100), (2, 100, 300))
        self.assertEqual(achievements.level_for(299), (2, 100, 300))
        self.assertEqual(achievements.level_for(600), (4, 600, 1000))

    def test_summary_counts_buildings_days_and_badges(self):
        rows = [{"building": "總圖書館", "visit_date": f"2026-12-{day:02d}"} for day in range(1, 11)]
        rows += [{"building": name, "visit_date": "2026-12-01"} for name in ("新齋", "仁齋", "游泳池", "不存在的樓")]
        result = achievements.summary(rows)
        self.assertEqual(result["visit_counts"]["總圖書館"], 10)
        self.assertNotIn("不存在的樓", result["visit_counts"])
        earned = {badge["id"] for badge in result["badges"] if badge["earned"]}
        self.assertEqual(earned, {"first-step", "bookworm"})
        # 4 棟新建築 + 9 次重訪 + 2 個徽章
        self.assertEqual(result["xp"], 4 * 50 + 9 * 10 + 2 * 100)
        self.assertEqual(result["visited"][0], "總圖書館")
        self.assertGreater(result["total_buildings"], 50)
        self.assertNotIn(achievements.GENERIC_NAME, achievements.named_buildings())

    def test_check_in_requires_a_named_building_and_good_accuracy(self):
        db = MagicMock()
        db.table.return_value.upsert.return_value.execute.return_value = SimpleNamespace(data=[{"building": "x"}])
        with patch.object(achievements, "building_name", return_value="台達館"):
            self.assertEqual(achievements.record_visit(db, "me", 24.79, 120.99, 20, date(2026, 12, 9)),
                             {"building": "台達館", "new": True})
            self.assertIsNone(achievements.record_visit(db, "me", 24.79, 120.99, 500, date(2026, 12, 9)))
        saved = db.table.return_value.upsert.call_args
        self.assertEqual(saved.args[0], {"profile_id": "me", "building": "台達館", "visit_date": "2026-12-09"})
        self.assertTrue(saved.kwargs["ignore_duplicates"])
        with patch.object(achievements, "building_name", return_value=None):
            self.assertIsNone(achievements.record_visit(db, "me", 0, 0, 5, date(2026, 12, 9)))

    def test_real_building_lookup(self):
        from services.campus_render import campus_scene
        feature = next(item for item in campus_scene()["buildings"]["features"] if item["properties"]["name"] == "台達館")
        ring = feature["geometry"]["coordinates"][0]
        lon = sum(point[0] for point in ring[:-1]) / (len(ring) - 1)
        lat = sum(point[1] for point in ring[:-1]) / (len(ring) - 1)
        self.assertEqual(achievements.building_name(lon, lat), "台達館")


COURSE = {"course_id": "11510TEST100", "course_name": "線性代數", "course_classroom": "台達103",
          "course_teacher_name": "王老師", "course_time": {"一": ["1", "2"], "三": ["5"]}}


class CalendarExportTests(unittest.TestCase):
    def setUp(self):
        self.text = ical.calendar([COURSE], [
            {"id": "e1", "title": "社團, 練習", "event_date": "2026-12-10", "start_minute": 1080, "end_minute": 1200,
             "recurrence": "weekly", "repeat_until": "2027-01-07"},
            {"id": "e2", "title": "期末考", "event_date": "2027-01-04", "start_minute": 0, "end_minute": 1440,
             "recurrence": "once", "repeat_until": None},
        ], date(2026, 12, 9), now=datetime(2026, 12, 9, tzinfo=timezone.utc))
        self.unfolded = self.text.replace("\r\n ", "")

    def test_classes_repeat_weekly_until_the_end_of_term_and_skip_holidays(self):
        self.assertTrue(self.text.startswith("BEGIN:VCALENDAR\r\n") and self.text.endswith("END:VCALENDAR\r\n"))
        self.assertEqual(self.unfolded.count("BEGIN:VEVENT"), 4)
        # 週一第 1、2 節合併成一個 08:00–09:50 的事件，從學期第一個週一開始
        self.assertIn("DTSTART;TZID=Asia/Taipei:20260907T080000", self.unfolded)
        self.assertIn("DTEND;TZID=Asia/Taipei:20260907T095000", self.unfolded)
        self.assertIn("RRULE:FREQ=WEEKLY;UNTIL=20261220T155959Z", self.unfolded)
        # 9/28、10/26 是週一放假日
        self.assertIn("EXDATE;TZID=Asia/Taipei:20260928T080000,20261026T080000", self.unfolded)
        # 週三第 5 節（13:20），學期第一個週三是 9/9；11/11 放假
        self.assertIn("DTSTART;TZID=Asia/Taipei:20260909T132000", self.unfolded)
        self.assertIn("EXDATE;TZID=Asia/Taipei:20261111T132000", self.unfolded)
        self.assertIn("LOCATION:台達103", self.unfolded)

    def test_custom_events_and_escaping(self):
        self.assertIn("SUMMARY:社團\\, 練習", self.unfolded)
        self.assertIn("RRULE:FREQ=WEEKLY;UNTIL=20270107T155959Z", self.unfolded)
        self.assertIn("DTSTART;VALUE=DATE:20270104\r\nDTEND;VALUE=DATE:20270105", self.unfolded)
        self.assertIn("UID:event-e1@nthu-friends", self.unfolded)

    def test_lines_are_folded_at_75_bytes_without_splitting_characters(self):
        long = ical.fold("SUMMARY:" + "很長的課名" * 20)
        for line in long.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        self.assertEqual(long.replace("\r\n ", ""), "SUMMARY:" + "很長的課名" * 20)

    def test_custom_courses_use_the_current_term(self):
        custom = {**COURSE, "course_id": "custom-abc"}
        first, last, _ = TEACHING_TERMS["11520"]
        events = ical.course_events(custom, date(2026, 12, 25))
        self.assertIn(f"RRULE:FREQ=WEEKLY;UNTIL={ical.utc_end_of(last)}", events[0])
        self.assertEqual(class_intervals(COURSE, "一", merge_consecutive=True), [(480, 590)])


class ServerFeatureTests(unittest.TestCase):
    def setUp(self):
        try:
            from react_app import server
        except ImportError as exc:
            self.skipTest(f"server dependencies missing: {exc}")
        self.server = server

    def test_feed_links_use_the_public_address(self):
        request = SimpleNamespace(headers={"x-forwarded-proto": "https", "host": "api.example.com"},
                                  url=SimpleNamespace(scheme="http", netloc="internal:8000"))
        with patch.dict("os.environ", {}, clear=True):
            links = self.server.feed_links(request, "t" * 32)
        self.assertEqual(links["url"], "https://api.example.com/calendar/" + "t" * 32 + ".ics")
        self.assertTrue(links["webcal"].startswith("webcal://api.example.com/"))
        self.assertTrue(links["google"].startswith("https://calendar.google.com/calendar/r?cid=webcal%3A%2F%2F"))
        self.assertEqual(self.server.feed_links(request, None), {"url": None})

    def test_unknown_feed_token_is_not_found(self):
        db = MagicMock()
        db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        with patch.object(self.server, "admin_client", return_value=db):
            response = self.server.calendar_feed(SimpleNamespace(path_params={"token": "x" * 32}))
        self.assertEqual(response.status_code, 404)

    def test_editing_a_profile_never_changes_the_friend_code(self):
        db = MagicMock()
        request = SimpleNamespace(path_params={"action": "profile"}, query_params={}, method="POST")
        body = {"name": "Ming", "department": "CS", "preferred_language": "en", "friend_code": "HACKED"}
        profile = {"id": "me", "department": "CS", "friend_code": "MING_1"}
        with patch.object(self.server, "identity", return_value=("a@b.c", "Ming")), \
                patch.object(self.server, "admin_client", return_value=db), \
                patch.object(self.server, "own_profile", return_value=profile):
            self.server.handle(request, body)
        self.assertNotIn("friend_code", db.table.return_value.update.call_args.args[0])
        db.table.return_value.insert.assert_not_called()

    def test_receipt_scan_action(self):
        result = self.server.write_action("receipt-scan", {"codes": [LEFT]}, None, "me", {"id": "p"}, None, None)
        self.assertEqual(result["invoice"], "AB-12345678")


if __name__ == "__main__":
    unittest.main()


class FeedbackRoundTests(unittest.TestCase):
    """第二輪：使用者回饋（匯入課表、好友 ID、打招呼、通勤示意圖、快取）。"""

    def test_course_codes_are_found_in_pasted_text(self):
        from services import schedule
        catalogue = {"11510CS  135501": {}, "11510MATH102001": {}, "11510AES 450100": {}}
        text = "選課結果\n11510CS  135501 計算機程式設計\n11510MATH102001\nAES 450100 (no term)\n11510XX 999999\n11510CS135501"
        found, unknown = schedule.extract_course_ids(text, catalogue)
        self.assertEqual(found, ["11510CS  135501", "11510MATH102001", "11510AES 450100"])
        self.assertEqual(unknown, ["11510XX 999999"])
        self.assertEqual(schedule.extract_course_ids("", catalogue), ([], []))

    def test_new_friend_code_is_six_digits_and_skips_taken_ones(self):
        from services import campus_profiles
        db = MagicMock()
        lookup = db.table.return_value.select.return_value.eq.return_value.execute
        lookup.side_effect = [SimpleNamespace(data=[{"id": "other"}]), SimpleNamespace(data=[])]
        with patch.object(campus_profiles.secrets, "randbelow", side_effect=[0, 382_913]):
            self.assertEqual(campus_profiles.new_friend_code(db), "482913")

    def test_profile_creation_retries_only_a_friend_code_collision(self):
        from postgrest.exceptions import APIError
        from services import campus_profiles

        def failure(constraint):
            return APIError({"code": "23505", "message": f'duplicate key value violates unique constraint "{constraint}"'})

        db = MagicMock()
        insert = db.table.return_value.insert
        with patch.object(campus_profiles, "new_friend_code", side_effect=["111111", "222222", "333333"]):
            insert.return_value.execute.side_effect = [failure("profiles_friend_code_case_insensitive"), None]
            campus_profiles.create_profile(db, {"name": "Ming"})
            self.assertEqual(insert.call_args.args[0], {"name": "Ming", "friend_code": "222222"})
            insert.return_value.execute.side_effect = [failure("profiles_email_key")]
            with self.assertRaises(APIError):
                campus_profiles.create_profile(db, {"name": "Ming"})

    def test_friend_id_input_accepts_new_and_older_ids(self):
        from services import campus_profiles
        self.assertEqual(campus_profiles.normalize_friend_id(" 482 913 "), "482913")
        self.assertEqual(campus_profiles.normalize_friend_id("４８２９１３"), "482913")
        self.assertEqual(campus_profiles.normalize_friend_id("ming_1"), "MING_1")
        with self.assertRaisesRegex(ValueError, "找不到"):
            campus_profiles.normalize_friend_id("%")

    def test_pokes_need_friendship_and_respect_cooldown(self):
        from services import pokes
        db = MagicMock()
        with patch.object(pokes, "friend_connections", return_value=({"friend"}, set(), set())):
            with self.assertRaisesRegex(ValueError, "已確認的好友"):
                pokes.send(db, "me", "stranger")
            recent = db.table.return_value.select.return_value.eq.return_value.eq.return_value.gte.return_value.limit.return_value.execute
            recent.return_value = SimpleNamespace(data=[{"id": 1}])
            with self.assertRaisesRegex(ValueError, "稍等"):
                pokes.send(db, "me", "friend")
            recent.return_value = SimpleNamespace(data=[])
            pokes.send(db, "me", "friend")
        db.table.return_value.insert.assert_called_once_with({"from_id": "me", "to_id": "friend"})

    def test_collected_pokes_are_marked_seen_and_merged_per_sender(self):
        from services import pokes
        db = MagicMock()
        pending = db.table.return_value.select.return_value.eq.return_value.is_.return_value.gte.return_value.order.return_value.limit.return_value.execute
        pending.return_value = SimpleNamespace(data=[{"id": 1, "from_id": "a", "created_at": "t1"},
                                                     {"id": 2, "from_id": "a", "created_at": "t2"}])
        db.table.return_value.select.return_value.in_.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "a", "name": "小明", "avatar": ""}])
        result = pokes.collect(db, "me")
        self.assertEqual(result, [{"id": 2, "from": "a", "name": "小明", "at": "t2"}])
        self.assertEqual(db.table.return_value.update.return_value.in_.call_args.args, ("id", [1, 2]))

    def test_transport_geometry_is_small_and_complete(self):
        import json
        from services.transport_view import search_places, simplify, transport_geometry
        geometry = transport_geometry()
        self.assertLess(len(json.dumps(geometry)), 120_000)
        self.assertEqual(set(geometry["bus"]["routes"]), {"紅線", "綠線"})
        for route in geometry["bus"]["routes"].values():
            self.assertTrue(set(route["stops"]) <= set(geometry["bus"]["stops"]))
            self.assertEqual(len(route["stops"]), len(route["minutes"]))
        self.assertEqual(len(geometry["bikes"]), 4)
        kinds = {place["kind"] for place in search_places()}
        self.assertTrue({"bus", "bike", "building"} <= kinds)
        self.assertEqual(simplify([[0, 0], [1, 0.0000001], [2, 0]], 0.001), [[0, 0], [2, 0]])

    def test_ttl_cache_expires(self):
        try:
            from react_app import server
        except ImportError as exc:
            self.skipTest(str(exc))
        cache = server.TTLCache(seconds=10, size=2)
        with patch.object(server.time, "monotonic", return_value=100):
            cache.put("a", 1)
            cache.put("b", 2)
            cache.put("c", 3)
            self.assertIsNone(cache.get("a"))
            self.assertEqual(cache.get("c"), 3)
        with patch.object(server.time, "monotonic", return_value=111):
            self.assertIsNone(cache.get("c"))

    def test_public_map_routes_are_cacheable(self):
        try:
            from starlette.testclient import TestClient
            from react_app import server
        except ImportError as exc:
            self.skipTest(str(exc))
        client = TestClient(server.app)
        for path in ("/transport-map.json", "/campus-search.json"):
            response = client.get(path, headers={"Accept-Encoding": "gzip"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("max-age", response.headers["cache-control"])
            self.assertEqual(response.headers.get("content-encoding"), "gzip")
