import secrets
import time

import requests
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from rest_framework import exceptions
from rest_framework.response import Response

from plane.db.models import SocialLoginConnection
from .policy import config, require_setup, verified_user
from .session import PublicAuthEndpoint, start_session


def configuration(key):
    value = config(key)
    if not value:
        raise exceptions.ValidationError(
            {"error": "Login provider is not configured."}
        )
    return value


class GithubStateEndpoint(PublicAuthEndpoint):
    def post(self, request):
        require_setup()
        client_id = configuration("GITHUB_CLIENT_ID")
        configuration("GITHUB_CLIENT_SECRET")
        state = secrets.token_urlsafe()
        request.session["github_login"] = [state, time.time(), client_id]
        return Response({"state": state})


def github_profile(request, code):
    pending = request.session.pop("github_login", None)
    # Old sessions and flows started against a previous OAuth app must restart.
    if not isinstance(pending, list) or len(pending) != 3:
        raise exceptions.PermissionDenied({"error": "Invalid or expired login state."})
    expected, issued, client_id = pending
    state = request.data.get("state")
    if (
        not expected
        or client_id != configuration("GITHUB_CLIENT_ID")
        or time.time() - issued > 600
        or not isinstance(state, str)
        or not constant_time_compare(state, expected)
    ):
        raise exceptions.PermissionDenied(
            {"error": "Invalid or expired login state."}
        )

    response = requests.post(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": client_id,
            "client_secret": configuration("GITHUB_CLIENT_SECRET"),
            "code": code,
        },
        headers={"Accept": "application/json"},
        timeout=10,
    )
    response.raise_for_status()
    access_token = response.json()["access_token"]
    emails = requests.get(
        "https://api.github.com/user/emails",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    emails.raise_for_status()
    email = next(
        (
            item["email"]
            for item in emails.json()
            if item["primary"] and item["verified"]
        ),
        None,
    )
    return {"email": email}


def google_profile(credential):
    # Trust the instance's audience, never a client ID supplied by a browser.
    info = id_token.verify_oauth2_token(
        credential, Request(), configuration("GOOGLE_CLIENT_ID")
    )
    return {
        "email": (
            info.get("email") if info.get("email_verified") is True else None
        ),
        "first_name": info.get("given_name", ""),
        "last_name": info.get("family_name", ""),
    }


class OauthEndpoint(PublicAuthEndpoint):
    def post(self, request):
        require_setup()
        medium = request.data.get("medium")
        credential = request.data.get("credential")
        if (
            medium not in ("google", "github")
            or not isinstance(credential, str)
            or not credential
        ):
            return Response(
                {"error": "Invalid login provider or credential."}, status=400
            )
        try:
            if medium == "google":
                profile = google_profile(credential)
            else:
                profile = github_profile(request, credential)
            email = (profile.pop("email") or "").strip().lower()
            validate_email(email)
        except (
            GoogleAuthError,
            requests.RequestException,
            KeyError,
            ValueError,
            ValidationError,
        ):
            return Response(
                {"error": "Could not verify the login account."}, status=401
            )

        user, created = verified_user(email, **profile)
        SocialLoginConnection.objects.update_or_create(
            medium=medium,
            user=user,
            defaults={
                "token_data": None,
                "extra_data": {},
                "last_login_at": timezone.now(),
            },
        )
        return start_session(request, user, medium, created=created)
