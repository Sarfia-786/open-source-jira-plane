from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from plane.db.models import SocialLoginConnection, User
from plane.license.models import InstanceAdmin, InstanceConfiguration
from .base import ConfiguredAPITest


def browser():
    return APIClient(enforce_csrf_checks=True, HTTP_USER_AGENT="plane/test")


def bootstrap(client):
    response = client.get("/api/auth/csrf/")
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    return response.data["csrf_token"]


@override_settings(SKIP_ENV_VAR=True, POSTHOG_ENABLED=False)
class BrowserTests(ConfiguredAPITest):
    password = "Orbit!Lemons24"
    me = "/api/users/me/"
    sign_in = "/api/sign-in/"

    def setUp(self):
        super().setUp()
        self.user = User.objects.create(
            email="member@example.com", username="member"
        )
        self.user.set_password(self.password)
        self.user.save()
        self.credentials = {
            "email": self.user.email,
            "password": self.password,
        }
        self.client = browser()
        self.client.credentials(HTTP_X_CSRFTOKEN=bootstrap(self.client))
        for key, value in [
            ("ENABLE_MAGIC_LINK_LOGIN", "0"),
            ("ENABLE_EMAIL_PASSWORD", "1"),
            ("ENABLE_SIGNUP", "1"),
        ]:
            InstanceConfiguration.objects.create(
                key=key, value=value, category="AUTH"
            )

    def login(self, client=None):
        client = client or self.client
        response = client.post(
            self.sign_in,
            self.credentials,
            format="json",
            HTTP_X_CSRFTOKEN=bootstrap(client),
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(set(response.data), {"user", "csrf_token"})
        client.credentials(HTTP_X_CSRFTOKEN=response.data["csrf_token"])
        return response


class SessionTests(BrowserTests):
    def test_anonymous_csrf_and_origin(self):
        untrusted = browser()
        for path in (
            self.sign_in,
            "/api/sign-up/",
            "/api/forgot-password/",
            "/api/magic-sign-in/",
            "/api/social-auth/",
            "/api/instances/admins/sign-in/",
            "/api/sign-out/",
        ):
            with self.subTest(path=path):
                response = untrusted.post(
                    path, self.credentials, format="json"
                )
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.data["code"], "csrf_failed")
        response = self.client.post(
            self.sign_in,
            self.credentials,
            HTTP_ORIGIN="https://untrusted.invalid",
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.cookies)
        self.assertEqual(
            self.client.post(
                self.sign_in, self.credentials, HTTP_ORIGIN=settings.WEB_URL
            ).status_code,
            200,
        )

    @override_settings(
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_AGE=900,
    )
    def test_login_rotates_id_and_csrf_and_prevents_profile_escalation(self):
        session = self.client.session
        session["test"] = True
        session.save()
        previous = session.session_key
        stale = bootstrap(self.client)
        login = self.login()
        cookie = login.cookies[settings.SESSION_COOKIE_NAME]
        self.assertNotEqual(previous, cookie.value)
        self.assertFalse(Session.objects.filter(pk=previous).exists())
        self.assertEqual(int(cookie["max-age"]), 900)
        for name in (settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME):
            self.assertTrue(login.cookies[name]["httponly"])
            self.assertTrue(login.cookies[name]["secure"])
            self.assertEqual(login.cookies[name]["samesite"], "Lax")
        self.client.credentials(HTTP_X_CSRFTOKEN=stale)
        self.assertEqual(
            self.client.patch(self.me, {"first_name": "bad"}).status_code, 403
        )
        self.client.credentials(HTTP_X_CSRFTOKEN=login.data["csrf_token"])
        response = self.client.patch(
            self.me,
            {
                "first_name": "Alex",
                "is_superuser": True,
                "is_staff": True,
                "is_email_verified": True,
                "password": "overwritten",
                "email": "attacker@example.com",
                "is_password_autoset": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn("password", response.data)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Alex")
        self.assertEqual(self.user.email, self.credentials["email"])
        self.assertTrue(self.user.check_password(self.password))
        self.assertFalse(
            self.user.is_superuser
            or self.user.is_staff
            or self.user.is_email_verified
            or self.user.is_password_autoset
        )

    def test_logout_revokes_cookie_and_requires_csrf(self):
        self.login()
        clone = browser()
        key = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        clone.cookies[settings.SESSION_COOKIE_NAME] = key
        self.assertEqual(clone.get(self.me).status_code, 200)
        self.assertEqual(clone.post("/api/sign-out/").status_code, 403)
        self.assertEqual(self.client.post("/api/sign-out/").status_code, 200)
        self.assertFalse(Session.objects.filter(pk=key).exists())
        self.assertEqual(clone.get(self.me).status_code, 401)

    def test_expiry_and_legacy_credentials(self):
        self.login()
        key = self.client.session.session_key
        Session.objects.filter(pk=key).update(
            expire_date=timezone.now() - timedelta(seconds=1)
        )
        self.client.credentials(HTTP_AUTHORIZATION="Bearer obsolete")
        self.assertEqual(self.client.get(self.me).status_code, 401)

    def test_sign_in_never_creates_users_or_reactivates_disabled_accounts(
        self,
    ):
        response = self.client.post(
            self.sign_in,
            {"email": "unknown@example.com", "password": self.password},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(User.objects.count(), 1)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(
            self.client.post(self.sign_in, self.credentials).status_code, 403
        )
        self.assertEqual(self.client.get(self.me).status_code, 401)

    def test_signup_validates_password_and_instance_policy(self):
        data = {"email": "new@example.com", "password": "password"}
        self.assertEqual(
            self.client.post("/api/sign-up/", data).status_code, 400
        )
        data["password"] = self.password
        InstanceConfiguration.objects.filter(key="ENABLE_SIGNUP").update(
            value="0"
        )
        self.assertEqual(
            self.client.post("/api/sign-up/", data).status_code, 403
        )
        InstanceConfiguration.objects.filter(key="ENABLE_SIGNUP").update(
            value="1"
        )
        self.assertEqual(
            self.client.post("/api/sign-up/", data).status_code, 200
        )
        self.assertEqual(self.client.get(self.me).data["email"], data["email"])

    @patch("plane.authentication.password.forgot_password.delay")
    def test_password_reset_is_single_use_and_invalidates_sessions(self, send):
        old = browser()
        self.login(old)
        forgot = "/api/forgot-password/"
        unknown = self.client.post(
            forgot, {"email": "unregistered@example.com"}
        )
        send.assert_not_called()
        known = self.client.post(
            forgot, {"email": self.user.email}, HTTP_HOST="testserver"
        )
        self.assertEqual(unknown.data, known.data)
        _, _, uid, token, site = send.call_args.args
        self.assertEqual(site, settings.WEB_URL)
        url = f"/api/reset-password/{uid}/{token}/"
        data = {"new_password": "New!Celestial891"}
        self.assertEqual(
            self.client.post(url.replace(token, "bad"), data).status_code, 401
        )
        self.assertEqual(browser().post(url, data).status_code, 403)
        self.assertEqual(
            self.client.post(url, {"new_password": "password"}).status_code,
            400,
        )
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(old.get(self.me).status_code, 401)
        self.assertEqual(self.client.get(self.me).status_code, 200)
        self.client.credentials(HTTP_X_CSRFTOKEN=response.data["csrf_token"])
        self.assertEqual(self.client.post(url, data).status_code, 401)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(data["new_password"]))

    def test_password_change_keeps_only_current_login(self):
        other = browser()
        self.login(other)
        self.login()
        key = self.client.session.session_key
        data = {
            "old_password": self.password,
            "new_password": "Quince!Moon42",
            "confirm_password": "Quince!Moon42",
        }
        response = self.client.post("/api/users/me/change-password/", data)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotEqual(key, self.client.session.session_key)
        self.assertEqual(self.client.get(self.me).status_code, 200)
        self.assertEqual(other.get(self.me).status_code, 401)

    def test_instance_keys_are_private_and_last_admin_is_protected(self):
        self.instance.whitelist_emails = "private@example.com"
        self.instance.save()
        url = "/api/instances/"
        result = self.client.get(url)
        self.assertEqual(result.status_code, 200)
        for field in ("api_key", "license_key", "whitelist_emails"):
            self.assertNotIn(field, result.data)
        self.login()
        self.assertEqual(
            self.client.get(url + "configurations/").status_code, 403
        )
        admin = InstanceAdmin.objects.create(
            instance=self.instance, user=self.user
        )
        self.assertEqual(
            self.client.get(url + "configurations/").status_code, 200
        )
        self.assertEqual(
            self.client.delete(url + f"admins/{admin.pk}/").status_code, 400
        )
        self.assertTrue(InstanceAdmin.objects.filter(pk=admin.pk).exists())

    def test_deactivation_clears_login_and_invalidates_current_cookie(self):
        self.login()
        key = self.client.session.session_key
        self.assertEqual(self.client.delete(self.me).status_code, 204)
        self.assertFalse(Session.objects.filter(pk=key).exists())
        self.assertEqual(self.client.get(self.me).status_code, 401)

    def test_disabled_login_method_cannot_create_session(self):
        InstanceConfiguration.objects.filter(
            key="ENABLE_EMAIL_PASSWORD"
        ).update(value="0")
        for path in (self.sign_in, "/api/sign-up/", "/api/magic-generate/"):
            self.assertEqual(
                self.client.post(path, self.credentials).status_code, 403
            )
        self.assertEqual(self.client.get(self.me).status_code, 401)

    def test_first_admin_requires_credentials_and_is_one_time(self):
        self.instance.is_setup_done = False
        self.instance.save()
        url = "/api/instances/admins/sign-in/"
        self.assertEqual(
            self.client.post(
                url, {**self.credentials, "password": "wrong"}
            ).status_code,
            403,
        )
        result = self.client.post(url, self.credentials)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.client.get(self.me).status_code, 200)
        self.client.credentials(HTTP_X_CSRFTOKEN=result.data["csrf_token"])
        self.assertEqual(
            self.client.post(url, self.credentials).status_code, 400
        )
        self.assertEqual(InstanceAdmin.objects.get().user_id, self.user.id)

    @patch("plane.authentication.oauth.id_token.verify_oauth2_token")
    def test_google_uses_server_audience_and_verified_email(self, verify):
        InstanceConfiguration.objects.create(
            key="GOOGLE_CLIENT_ID", value="configured", category="AUTH"
        )
        data = {
            "medium": "google",
            "credential": "credential",
            "clientId": "untrusted",
        }
        verify.return_value = {
            "email": self.user.email,
            "email_verified": False,
        }
        url = "/api/social-auth/"
        self.assertEqual(self.client.post(url, data).status_code, 401)
        self.assertEqual(verify.call_args.args[2], "configured")
        verify.return_value["email_verified"] = True
        self.assertEqual(self.client.post(url, data).status_code, 200)
        self.assertEqual(self.client.get(self.me).status_code, 200)
        self.assertIsNone(SocialLoginConnection.objects.get().token_data)

    @patch("plane.authentication.oauth.requests.get")
    @patch("plane.authentication.oauth.requests.post")
    def test_github_requires_session_bound_state(self, exchange, emails):
        for key in ("GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET"):
            InstanceConfiguration.objects.create(
                key=key, value="configured", category="AUTH"
            )
        url = "/api/social-auth/"
        state = self.client.post(url + "github/state/").data["state"]
        data = {"medium": "github", "credential": "code", "state": state}
        other = browser()
        self.assertEqual(
            other.post(
                url, data, HTTP_X_CSRFTOKEN=bootstrap(other)
            ).status_code,
            403,
        )
        exchange.assert_not_called()
        exchange.return_value.json.return_value = {"access_token": "secret"}
        emails.return_value.json.return_value = [
            {"email": self.user.email, "primary": True, "verified": True}
        ]
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(SocialLoginConnection.objects.get().token_data)
        self.client.credentials(HTTP_X_CSRFTOKEN=response.data["csrf_token"])
        self.assertEqual(self.client.post(url, data).status_code, 403)
        exchange.assert_called_once()
