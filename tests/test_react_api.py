import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from starlette.exceptions import HTTPException

from react_app import server


def get(action, token=None):
    request = SimpleNamespace(path_params={"action": action}, query_params={}, method="GET",
                              headers={"authorization": f"Bearer {token}"} if token else {})
    return server.handle(request, {})


class ReactApiTests(unittest.TestCase):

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
