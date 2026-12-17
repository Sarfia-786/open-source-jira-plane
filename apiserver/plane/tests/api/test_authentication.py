# Python import
from unittest.mock import patch

from django.test import override_settings

# Django imports
from django.urls import reverse

# Third Party imports
from rest_framework import status
from .base import ConfiguredAPITest
from plane.license.models import InstanceConfiguration

# Module imports
from plane.db.models import User
from plane.settings.redis import redis_instance


@override_settings(SKIP_ENV_VAR=True, POSTHOG_ENABLED=False)
class LoginTestCase(ConfiguredAPITest):
    def setUp(self):
        super().setUp()
        for key, value in {
            "ENABLE_MAGIC_LINK_LOGIN": "1",
            "ENABLE_EMAIL_PASSWORD": "1",
            "EMAIL_HOST": "smtp.example.org",
            "EMAIL_FROM": "sender@example.org",
            "EMAIL_HOST_USER": "mailer",
            "EMAIL_HOST_PASSWORD": "test-password",
        }.items():
            InstanceConfiguration.objects.create(
                key=key, value=value, category="AUTH"
            )
        send = patch("plane.authentication.magic.magic_link.delay")
        self.send_code = send.start()
        self.addCleanup(send.stop)
        self.addCleanup(redis_instance().delete, "magic_user@example.com")


class SignInEndpointTests(LoginTestCase):
    def setUp(self):
        super().setUp()
        user = User.objects.create(email="user@example.com")
        user.set_password("user@123")
        user.save()

    def test_without_data(self):
        url = reverse("sign-in")
        response = self.client.post(url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_email_validity(self):
        url = reverse("sign-in")
        response = self.client.post(
            url,
            {"email": "useremail.com", "password": "user@123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data, {"error": "Please provide a valid email address."}
        )

    def test_password_validity(self):
        url = reverse("sign-in")
        response = self.client.post(
            url,
            {"email": "user@example.com", "password": "user123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data,
            {
                "error": "Sorry, we could not find a user with the provided credentials. Please try again."
            },
        )

    def test_user_exists(self):
        url = reverse("sign-in")
        response = self.client.post(
            url,
            {"email": "user@email.so", "password": "user123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data,
            {
                "error": "Sorry, we could not find a user with the provided credentials. Please try again."
            },
        )

    def test_session_behind_loopback_proxy_without_client_address(self):
        self.client.defaults["REMOTE_ADDR"] = None
        signed_in = self.client.post(
            reverse("sign-in"),
            {"email": "user@example.com", "password": "user@123"},
            format="json",
        )
        self.assertEqual(signed_in.status_code, 200)
        self.assertEqual(self.client.get("/api/users/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/sign-out/").status_code, 200)
        user = User.objects.get(email="user@example.com")
        self.assertEqual(user.last_login_ip, "")
        self.assertEqual(user.last_logout_ip, "")
        self.assertEqual(self.client.get("/api/users/me/").status_code, 401)

    def test_user_login(self):
        url = reverse("sign-in")

        response = self.client.post(
            url,
            {"email": "user@example.com", "password": "user@123"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data.get("user").get("email"),
            "user@example.com",
        )


class MagicLinkGenerateEndpointTests(LoginTestCase):
    def setUp(self):
        super().setUp()
        user = User.objects.create(email="user@example.com")
        user.set_password("user@123")
        user.save()

    def test_without_data(self):
        url = reverse("magic-generate")
        response = self.client.post(url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_email_validity(self):
        url = reverse("magic-generate")
        response = self.client.post(
            url, {"email": "useremail.com"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data, {"error": "Please provide a valid email address."}
        )

    def test_magic_generate(self):
        url = reverse("magic-generate")

        ri = redis_instance()
        ri.delete("magic_user@example.com")

        response = self.client.post(
            url, {"email": "user@example.com"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_max_generate_attempt(self):
        url = reverse("magic-generate")

        ri = redis_instance()
        ri.delete("magic_user@example.com")

        for _ in range(4):
            response = self.client.post(
                url,
                {"email": "user@example.com"},
                format="json",
            )

        response = self.client.post(
            url,
            {"email": "user@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data,
            {"error": "Max attempts exhausted. Please try again later."},
        )


class MagicSignInEndpointTests(LoginTestCase):
    def setUp(self):
        super().setUp()
        user = User.objects.create(email="user@example.com")
        user.set_password("user@123")
        user.save()

    def test_without_data(self):
        url = reverse("magic-sign-in")
        response = self.client.post(url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data, {"error": "User token and key are required"}
        )

    def test_expired_invalid_magic_link(self):
        ri = redis_instance()
        ri.delete("magic_user@example.com")

        url = reverse("magic-sign-in")
        response = self.client.post(
            url,
            {"key": "magic_user@example.com", "token": "xxxx-xxxxx-xxxx"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data,
            {"error": "The magic code/link has expired please try again"},
        )

    def test_invalid_magic_code(self):
        ri = redis_instance()
        ri.delete("magic_user@example.com")
        ## Create Token
        url = reverse("magic-generate")
        self.client.post(url, {"email": "user@example.com"}, format="json")

        url = reverse("magic-sign-in")
        response = self.client.post(
            url,
            {"key": "magic_user@example.com", "token": "xxxx-xxxxx-xxxx"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data,
            {"error": "Your login code was incorrect. Please try again."},
        )

    def test_magic_code_sign_in(self):
        ri = redis_instance()
        ri.delete("magic_user@example.com")
        ## Create Token
        url = reverse("magic-generate")
        self.client.post(url, {"email": "user@example.com"}, format="json")

        token = self.send_code.call_args.args[2]
        self.assertNotIn(token.encode(), ri.get("magic_user@example.com"))

        url = reverse("magic-sign-in")
        response = self.client.post(
            url,
            {"key": "magic_user@example.com", "token": token},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data.get("user").get("email"),
            "user@example.com",
        )
        self.assertIsNone(ri.get("magic_user@example.com"))
        replay = self.client.post(
            url,
            {"key": "magic_user@example.com", "token": token},
            format="json",
        )
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)
