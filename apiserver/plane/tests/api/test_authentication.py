# Python import
import json
from unittest.mock import patch

# Django imports
from django.urls import reverse
from django.utils import timezone

# Third Party imports
from rest_framework import status
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from .base import BaseAPITest

# Module imports
from plane.db.models import User
from plane.license.models import Instance
from plane.settings.redis import redis_instance


class ConfiguredInstanceAuthTest(BaseAPITest):
    @classmethod
    def setUpTestData(cls):
        Instance.objects.create(
            instance_name="Test",
            instance_id="test",
            last_checked_at=timezone.now(),
            is_setup_done=True,
        )

    def assert_user_tokens(self, response):
        user = User.objects.get(email="user@example.com")
        self.assertEqual(
            AccessToken(response.data["access_token"])["user_id"], str(user.pk)
        )
        self.assertEqual(
            RefreshToken(response.data["refresh_token"])["user_id"], str(user.pk)
        )


class SignInEndpointTests(ConfiguredInstanceAuthTest):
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

    @patch.dict("os.environ", {"ENABLE_SIGNUP": "0"})
    def test_unregistered_user_with_signup_disabled(self):
        url = reverse("sign-in")
        response = self.client.post(
            url,
            {"email": "user@email.so", "password": "user123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data,
            {
                "error": "New account creation is disabled. Please contact your site administrator"
            },
        )

    def test_user_login(self):
        url = reverse("sign-in")

        response = self.client.post(
            url,
            {"email": "user@example.com", "password": "user@123"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_user_tokens(response)


class MagicLinkGenerateEndpointTests(ConfiguredInstanceAuthTest):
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
            response.data, {"error": "Please provide valid detail"}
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


class MagicSignInEndpointTests(ConfiguredInstanceAuthTest):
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

        # Get the token
        user_data = json.loads(ri.get("magic_user@example.com"))
        token = user_data["token"]

        url = reverse("magic-sign-in")
        response = self.client.post(
            url,
            {"key": "magic_user@example.com", "token": token},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_user_tokens(response)
