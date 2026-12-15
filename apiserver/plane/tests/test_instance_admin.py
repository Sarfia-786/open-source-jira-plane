"""God Mode HTTP contracts. Run with Django's PostgreSQL test settings."""

import os
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.core.management import call_command
from django.db import connections
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase

from plane.bgtasks.magic_link_code_task import magic_link
from plane.db.models import SocialLoginConnection, User, Workspace
from plane.license.models import Instance, InstanceAdmin, InstanceConfiguration
from plane.license.utils.instance_value import (
    get_email_configuration,
    get_posthog_configuration,
)

BASE = "/api/instances/"
SETTINGS = BASE + "configurations/"
SETUP = BASE + "admins/sign-in/"
SMTP = {
    "EMAIL_HOST": "mail.example.org",
    "EMAIL_PORT": "2525",
    "EMAIL_FROM": "Support <help@example.org>",
    "EMAIL_HOST_USER": "mailer",
    "EMAIL_HOST_PASSWORD": "  test-only-password ",
    "EMAIL_USE_TLS": "1",
}
CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


@override_settings(CACHES=CACHE)
class FirstAdminTests(APITransactionTestCase):
    def test_parallel_claims_allow_just_one_first_admin(self):
        call_command("register_instance", "test", stdout=StringIO())
        gate = Barrier(2)

        def create(index):
            try:
                gate.wait(timeout=5)
                return (
                    APIClient()
                    .post(
                        SETUP,
                        {
                            "email": f"first{index}@example.org",
                            "password": "4dmin-test-passphrase",
                        },
                        format="json",
                    )
                    .status_code
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(create, range(2))), [200, 400])
        self.assertEqual(InstanceAdmin.objects.count(), 1)
        self.assertTrue(Instance.objects.get().is_setup_done)


@override_settings(CACHES=CACHE)
class InstanceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("register_instance", "test", stdout=StringIO())
        cls.instance = Instance.objects.get()
        cls.admin = User.objects.create(username="owner", email="owner@example.org")
        cls.member = User.objects.create(username="member", email="member@example.org")
        cls.role = InstanceAdmin.objects.create(instance=cls.instance, user=cls.admin)
        cls.instance.is_setup_done = True
        cls.instance.save()

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def save(self, changes, expected=200):
        response = self.client.patch(SETTINGS, changes, format="json")
        self.assertEqual(response.status_code, expected, response.content[:240])
        return response.json()

    def test_setup_existing_account_and_last_admin(self):
        self.role.delete()
        self.instance.is_setup_done = False
        self.instance.save()
        self.admin.set_password("previous-test-password")
        self.admin.save()
        self.client.force_authenticate(None)
        data = {"email": self.admin.email, "password": "incorrect"}
        self.assertEqual(self.client.post(SETUP, data).status_code, 403)
        self.assertFalse(InstanceAdmin.objects.exists())
        data["password"] = "previous-test-password"
        response = self.client.post(SETUP, data)
        self.assertEqual(response.status_code, 200, response.content[:100])
        self.assertIn("csrf_token", response.json())
        self.assertNotIn("access_token", response.json())
        self.assertEqual(self.client.get(SETTINGS).status_code, 200)
        self.assertEqual(self.client.post(SETUP, data).status_code, 400)
        role = InstanceAdmin.objects.get()
        self.assertEqual(
            self.client.delete(f"{BASE}admins/{role.id}/").status_code, 400
        )
        self.assertTrue(InstanceAdmin.objects.filter(user=self.admin).exists())

    def test_access_and_redaction(self):
        response = self.save(
            {
                **SMTP,
                "GITHUB_CLIENT_ID": "gh-client",
                "GITHUB_CLIENT_SECRET": "gh-private",
                "OPENAI_API_KEY": "ai-private",
            }
        )
        for row in response:
            if row["is_encrypted"]:
                self.assertEqual(row["value"], "")
        self.assertTrue(
            next(
                row["configured"]
                for row in response
                if row["key"] == "EMAIL_HOST_PASSWORD"
            )
        )
        for url in (BASE, SETTINGS, "/api/configs/", "/api/mobile-configs/"):
            body = self.client.get(url).content.decode()
            for private in (
                self.instance.api_key,
                "gh-private",
                "ai-private",
                SMTP["EMAIL_HOST_PASSWORD"],
            ):
                self.assertNotIn(private, body)
        self.client.force_authenticate(self.member)
        for method, url in (
            ("get", SETTINGS),
            ("patch", SETTINGS),
            ("post", SETTINGS + "check-smtp/"),
            ("patch", BASE),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(SETTINGS).status_code, [401, 403])
        self.assertNotIn("api_key", self.client.get(BASE).json())

    @override_settings(SKIP_ENV_VAR=False)
    @patch.dict(
        os.environ,
        {"EMAIL_HOST": "env.example.org", "EMAIL_HOST_PASSWORD": "env-password"},
    )
    def test_explicit_changes_override_launch_defaults_and_survive_reseeding(self):
        call_command("configure_instance", stdout=StringIO())
        self.assertEqual(get_email_configuration()[0], "env.example.org")
        self.save(SMTP)
        self.save({"EMAIL_FROM": "new@example.org"})
        call_command("configure_instance", stdout=StringIO())
        self.assertEqual(
            get_email_configuration(),
            (
                "mail.example.org",
                "mailer",
                SMTP["EMAIL_HOST_PASSWORD"],
                "2525",
                "1",
                "new@example.org",
            ),
        )
        row = InstanceConfiguration.objects.get(key="EMAIL_HOST_PASSWORD")
        self.assertTrue(row.is_encrypted and row.is_managed)
        self.assertNotIn("test-only-password", row.value)

    @override_settings(SKIP_ENV_VAR=False)
    @patch.dict(os.environ, {**SMTP, "GITHUB_CLIENT_ID": "original"})
    def test_secret_only_edits_keep_their_original_target(self):
        self.save(
            {"EMAIL_HOST_PASSWORD": "new-password", "GITHUB_CLIENT_SECRET": "new-key"}
        )
        with patch.dict(
            os.environ, {"EMAIL_HOST": "other.example.org", "GITHUB_CLIENT_ID": "other"}
        ):
            self.assertEqual(
                get_email_configuration()[:3],
                ("mail.example.org", "mailer", "new-password"),
            )
            self.assertEqual(
                self.client.get("/api/configs/").json()["github_client_id"], "original"
            )

    @patch("plane.license.api.views.instance.get_connection")
    @patch("plane.bgtasks.magic_link_code_task.get_connection")
    def test_worker_and_smtp_check_use_latest_credentials(self, worker, check):
        self.save({**SMTP, "ENABLE_MAGIC_LINK_LOGIN": "1"})
        self.assertTrue(self.client.get("/api/configs/").json()["magic_login"])
        self.save({"EMAIL_HOST_PASSWORD": "rotated"})
        result = self.client.post(
            SETTINGS + "check-smtp/", {"EMAIL_HOST": "ignored.example.org"}
        )
        self.assertEqual(result.status_code, 204)
        check.assert_called_once_with(
            host=SMTP["EMAIL_HOST"],
            port=2525,
            username="mailer",
            password="rotated",
            use_tls=True,
            timeout=6,
        )
        check.return_value.send_messages.assert_not_called()
        magic_link.run("test@example.org", "key", "code", "http://localhost")
        worker.assert_called_once_with(
            host=SMTP["EMAIL_HOST"],
            port=2525,
            username="mailer",
            password="rotated",
            use_tls=True,
        )
        worker.return_value.send_messages.assert_called_once()
        check.side_effect = OSError("rotated")
        error = self.client.post(SETTINGS + "check-smtp/")
        self.assertEqual(error.status_code, 400)
        self.assertNotIn("rotated", error.content.decode())
        self.save(
            {
                "EMAIL_HOST_PASSWORD": "",
                "EMAIL_HOST_USER": "",
                "EMAIL_HOST": "",
                "ENABLE_MAGIC_LINK_LOGIN": "0",
            }
        )
        for url in ("/api/configs/", "/api/mobile-configs/"):
            self.assertFalse(self.client.get(url).json()["is_smtp_configured"])
        self.assertEqual(
            self.client.post(
                "/api/magic-generate/", {"email": self.admin.email}
            ).status_code,
            403,
        )

    @patch("plane.authentication.magic.magic_link.delay")
    def test_relay_email_codes_follow_saved_settings(self, send):
        self.save(
            {
                "EMAIL_HOST": "relay.example.org",
                "EMAIL_FROM": "help@example.org",
                "ENABLE_MAGIC_LINK_LOGIN": "1",
            }
        )
        guest = APIClient()
        url = "/api/magic-generate/"
        self.assertTrue(guest.get("/api/configs/").json()["magic_login"])
        self.assertEqual(guest.post(url, {"email": self.member.email}).status_code, 200)
        send.assert_called_once()
        self.save({"ENABLE_MAGIC_LINK_LOGIN": "0"})
        self.assertFalse(guest.get("/api/configs/").json()["magic_login"])
        self.assertEqual(guest.post(url, {"email": self.member.email}).status_code, 403)
        send.assert_called_once()

    def test_bad_edits_are_atomic(self):
        self.save(SMTP)
        for invalid in (
            {"SECRET_KEY": "forbidden"},
            {"EMAIL_PORT": "65536"},
            {"EMAIL_FROM": "bad\nheader"},
            {"EMAIL_USE_TLS": "yes"},
            {"EMAIL_HOST": "different.test"},
            {"GITHUB_CLIENT_ID": "one"},
            {"EMAIL_HOST_PASSWORD": None},
            {"WORKSPACE_CREATION": "allowlist"},
            {"WORKSPACE_CREATION_ALLOWLIST": "not-an-email"},
        ):
            with self.subTest(field=next(iter(invalid))):
                self.save({"ENABLE_SIGNUP": "0", **invalid}, 400)
                self.assertFalse(
                    InstanceConfiguration.objects.filter(key="ENABLE_SIGNUP").exists()
                )
        self.assertEqual(get_email_configuration()[0], SMTP["EMAIL_HOST"])

    @patch("plane.authentication.session.auth_events.delay")
    @patch("plane.authentication.oauth.requests.get")
    @patch("plane.authentication.oauth.requests.post")
    @patch("plane.authentication.oauth.id_token.verify_oauth2_token")
    def test_oauth_rotations_take_effect_on_next_login(
        self, verify, exchange, profile, events
    ):
        self.save(
            {
                "GITHUB_CLIENT_ID": "project-1",
                "GITHUB_CLIENT_SECRET": "old",
                "GOOGLE_CLIENT_ID": "g-client",
            }
        )
        self.save({"GITHUB_CLIENT_SECRET": "new"})
        config = self.client.get("/api/configs/").json()
        self.assertEqual(config["google_client_id"], "g-client")
        self.assertEqual(config["github_client_id"], "project-1")
        verify.return_value = {"email": self.member.email, "email_verified": True}
        profile.return_value.json.return_value = [
            {"email": self.member.email, "primary": True, "verified": True}
        ]
        exchange.return_value.json.return_value = {"access_token": "oauth-test"}

        guest = APIClient()

        def state():
            return guest.post("/api/social-auth/github/state/").json()["state"]

        def login(provider, client_id, nonce=None):
            return guest.post(
                "/api/social-auth/",
                {
                    "clientId": client_id,
                    "credential": "test-code",
                    "medium": provider,
                    "state": nonce,
                },
                format="json",
            )

        pending = state()
        self.save({"GITHUB_CLIENT_ID": "project-2", "GITHUB_CLIENT_SECRET": "new"})
        self.assertEqual(login("github", "project-1", pending).status_code, 403)
        exchange.assert_not_called()
        self.assertEqual(login("google", "untrusted").status_code, 200)
        self.assertEqual(verify.call_args.args[-1], "g-client")
        self.assertEqual(login("github", "project-2", state()).status_code, 200)
        self.assertEqual(exchange.call_args.kwargs["data"]["client_id"], "project-2")
        self.assertEqual(exchange.call_args.kwargs["data"]["client_secret"], "new")
        self.assertNotIn("new", exchange.call_args.args[0])
        self.save(
            {"GITHUB_CLIENT_ID": "", "GITHUB_CLIENT_SECRET": "", "GOOGLE_CLIENT_ID": ""}
        )
        self.assertIsNone(self.client.get("/api/configs/").json()["github_client_id"])
        self.assertEqual(login("google", "g-client").status_code, 400)

    @patch("plane.authentication.session.auth_events.delay")
    @patch("plane.authentication.oauth.id_token.verify_oauth2_token")
    @override_settings(POSTHOG_ENABLED=True)
    def test_google_registration_follows_saved_signup_policy(self, verify, events):
        self.save({"GOOGLE_CLIENT_ID": "google-web", "ENABLE_SIGNUP": "0"})
        email = "new@example.org"
        verify.return_value = {"email": email, "email_verified": True}
        payload = {
            "medium": "google",
            "clientId": "google-web",
            "credential": "test-google-credential",
        }
        guest = APIClient()
        self.assertEqual(
            guest.post("/api/social-auth/", payload, format="json").status_code, 403
        )
        self.save({"ENABLE_SIGNUP": "1"})
        verify.return_value["email_verified"] = False
        self.assertIn(
            guest.post("/api/social-auth/", payload, format="json").status_code,
            (401, 403),
        )
        self.assertFalse(User.objects.filter(email=email).exists())
        verify.return_value["email_verified"] = True
        self.assertEqual(
            guest.post("/api/social-auth/", payload, format="json").status_code, 200
        )
        user = User.objects.get(email=email)
        self.assertTrue(user.is_email_verified)
        self.assertIsNone(SocialLoginConnection.objects.get(user=user).token_data)
        events.assert_called_once()

    @patch("plane.authentication.oauth.requests.get")
    @patch("plane.authentication.oauth.requests.post")
    def test_github_requires_a_verified_primary_email_and_an_active_user(
        self, exchange, fetch
    ):
        self.save({"GITHUB_CLIENT_ID": "project", "GITHUB_CLIENT_SECRET": "private"})
        exchange.return_value.json.return_value = {"access_token": "test-token"}
        payload = {"medium": "github", "clientId": "project", "credential": "code"}
        email = self.member.email
        self.member.is_active = False
        self.member.save()
        guest = APIClient()
        for verified, expected in [(False, 401), (True, 403)]:
            payload["state"] = guest.post("/api/social-auth/github/state/").json()[
                "state"
            ]
            fetch.return_value.json.return_value = [
                {"email": email, "verified": verified, "primary": True}
            ]
            self.assertEqual(
                guest.post("/api/social-auth/", payload, format="json").status_code,
                expected,
            )
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)

    def test_workspace_policy_applies_to_ui_status_and_creation(self):
        self.save({"WORKSPACE_CREATION": "admins"})
        data = {"name": "Team", "slug": "team"}
        self.client.force_authenticate(self.member)
        self.assertFalse(
            self.client.get("/api/users/me/instance-admin/").json()[
                "can_create_workspace"
            ]
        )
        self.assertEqual(self.client.post("/api/workspaces/", data).status_code, 403)
        self.assertFalse(Workspace.objects.exists())
        self.client.force_authenticate(self.admin)
        self.assertTrue(
            self.client.get("/api/users/me/instance-admin/").json()[
                "can_create_workspace"
            ]
        )
        self.save(
            {
                "WORKSPACE_CREATION": "allowlist",
                "WORKSPACE_CREATION_ALLOWLIST": "MEMBER@example.org, other@example.org",
            }
        )
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.post("/api/workspaces/", data).status_code, 403)
        self.member.is_email_verified = True
        self.member.save()
        result = self.client.post("/api/workspaces/", data)
        self.assertEqual(result.status_code, 201, result.content[:200])

    def test_profile_cannot_claim_an_allowlisted_identity(self):
        self.save(
            {
                "WORKSPACE_CREATION": "allowlist",
                "WORKSPACE_CREATION_ALLOWLIST": "allowed@example.org",
            }
        )
        self.member.is_email_verified = True
        self.member.save()
        self.client.force_authenticate(self.member)
        response = self.client.patch(
            "/api/users/me/",
            {"email": "allowed@example.org", "is_email_verified": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "member@example.org")
        self.assertTrue(self.member.is_email_verified)
        self.assertEqual(
            self.client.post(
                "/api/workspaces/", {"name": "Test", "slug": "test"}
            ).status_code,
            403,
        )

    @override_settings(POSTHOG_ENABLED=True)
    @patch.dict(
        os.environ,
        {
            "POSTHOG_API_KEY": "project-key",
            "POSTHOG_HOST": "https://telemetry.example.org",
        },
    )
    def test_telemetry_requires_operator_and_admin(self):
        for enabled in (False, True):
            response = self.client.patch(
                BASE,
                {"instance_name": "Acme", "is_telemetry_enabled": enabled},
                format="json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["instance_name"], "Acme")
            self.assertEqual(
                get_posthog_configuration()[0], "project-key" if enabled else None
            )
            self.assertEqual(
                self.client.get("/api/configs/").json()["posthog_api_key"],
                "project-key" if enabled else None,
            )
        with override_settings(POSTHOG_ENABLED=False):
            self.assertEqual(get_posthog_configuration(), (None, None))
