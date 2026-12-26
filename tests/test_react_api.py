import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from starlette.exceptions import HTTPException
from starlette.testclient import TestClient

from react_app import server


def get(action, token=None):
    request = SimpleNamespace(path_params={"action": action}, query_params={}, method="GET",
                              headers={"authorization": f"Bearer {token}"} if token else {})
    return server.handle(request, {})


class ReactApiTests(unittest.TestCase):
    def setUp(self):
        # 登入驗證與個人檔案有短暫快取，每個測試都要從乾淨的狀態開始
        server.VERIFIED_TOKENS.items.clear()
        server.PROFILES.items.clear()
        server.auth_client.cache_clear()

    def test_stale_database_connection_is_retried_once(self):
        import asyncio
        import httpx
        calls = []

        def handle(request, body):
            calls.append(1)
            if len(calls) == 1:
                raise httpx.RemoteProtocolError("Server disconnected")
            return {"ok": True}

        request = SimpleNamespace(method="GET")
        with patch.object(server, "handle", side_effect=handle):
            response = asyncio.run(server.api(request))
        self.assertEqual((response.status_code, len(calls)), (200, 2))

    def test_our_own_error_messages_reach_the_user(self):
        self.assertEqual(server.user_message(ValueError("請選擇要邀請的好友。")), "請選擇要邀請的好友。")
        self.assertEqual(server.user_message(ValueError("invalid literal for int()")), "請確認欄位內容或伺服器設定。")
        self.assertEqual(server.user_message(KeyError("id")), "請確認欄位內容或伺服器設定。")

    def test_anonymous_requests_never_access_the_database(self):
        with patch.object(server, "admin_client") as db:
            with self.assertRaises(HTTPException) as result:
                get("agenda")
            db.assert_not_called()
        self.assertEqual(result.exception.status_code, 401)

    def test_browser_config_only_returns_the_publishable_key(self):
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_example",
            "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_example",
        }):
            result = get("config")
        self.assertEqual(result, {"url": "https://example.supabase.co", "key": "sb_publishable_example"})

    def test_local_frontend_settings_supply_backend_public_credentials(self):
        frontend = {
            "VITE_SUPABASE_URL": "https://example.supabase.co",
            "VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_example",
        }
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(server, "local_secrets", return_value={}), \
                patch.object(server, "frontend_secrets", return_value=frontend):
            self.assertEqual(server.credentials(), ("https://example.supabase.co", "sb_publishable_example"))

    def test_legacy_local_secret_key_is_accepted_for_server_database_access(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(server, "local_secrets", return_value={"SUPABASE_KEY": "sb_secret_example"}):
            self.assertEqual(server.supabase_setting("SUPABASE_SERVICE_ROLE_KEY"), "sb_secret_example")

    def test_existing_account_uses_verified_google_email(self):
        user = SimpleNamespace(
            email="Existing@Example.test", email_confirmed_at="confirmed", user_metadata={"name": "Existing"},
            identities=[SimpleNamespace(provider="google", identity_data={"email": "existing@example.test", "email_verified": True})],
        )
        auth = Mock()
        auth.auth.get_user.return_value.user = user
        with patch.object(server, "credentials", return_value=("url", "key")), patch.object(server, "create_client", return_value=auth), \
             patch.object(server, "admin_client"), patch.object(server, "own_profile", return_value={"id": "retained-id"}) as profile:
            result = get("profile", "session")
        self.assertEqual(result["profile"]["id"], "retained-id")
        self.assertEqual(profile.call_args.args[1], "existing@example.test")
        auth.auth.get_user.assert_called_once_with("session")

    def test_unverified_login_cannot_link_an_existing_account(self):
        user = SimpleNamespace(
            email="existing@example.test", email_confirmed_at="confirmed",
            identities=[SimpleNamespace(provider="google", identity_data={"email": "existing@example.test", "email_verified": False})],
        )
        auth = Mock()
        auth.auth.get_user.return_value.user = user
        with patch.object(server, "credentials", return_value=("url", "key")), patch.object(server, "create_client", return_value=auth), \
             patch.object(server, "admin_client") as db:
            with self.assertRaises(HTTPException) as result:
                get("profile", "session")
        self.assertEqual(result.exception.status_code, 403)
        db.assert_not_called()

    def test_map_assets_are_available_without_a_session(self):
        module = server.map_module(None)
        self.assertEqual(module.status_code, 200)
        self.assertIn(b"export default function", module.body)
        self.assertTrue((server.ROOT / "static/campus-preview.webp").is_file())

    def test_map_details_are_compressed_and_public_in_both_profiles(self):
        client = TestClient(server.app)
        for profile in ("0", "1"):
            with self.subTest(profile=profile):
                response = client.get("/campus-map-details.json", params={"compact": profile},
                                      headers={"Accept-Encoding": "gzip"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Content-Encoding"], "gzip")
                self.assertTrue(response.json()["architecture"]["columns"])

    def test_friend_schedule_layout_preserves_private_and_legacy_responses(self):
        request = SimpleNamespace(path_params={"action": "friend-schedule"}, query_params={"id": "friend", "layout": "1"},
                                  method="GET", headers={"authorization": "Bearer session"})
        with patch.object(server, "identity", return_value=("a@example.test", "User")), \
                patch.object(server, "admin_client"), patch.object(server, "own_profile", return_value={"id": "own"}), \
                patch.object(server.campus_profiles, "friend_schedule", return_value=None) as shared:
            self.assertIsNone(server.handle(request, {}))
            course = {"course_id": "42", "course_time": {"一": ["1", "2"]}}
            shared.return_value = [course]
            self.assertEqual(server.handle(request, {})["grid"]["一"][0]["time"], "08:00–09:50")
            request.query_params.pop("layout")
            self.assertEqual(server.handle(request, {}), [course])
