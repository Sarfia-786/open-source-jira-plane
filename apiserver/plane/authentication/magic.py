import json
import secrets
import string

from django.conf import settings
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework import exceptions
from rest_framework.response import Response

from plane.bgtasks.magic_link_code_task import magic_link
from plane.db.models import User
from plane.settings.redis import redis_instance

from .policy import (
    config,
    email_from,
    magic_enabled,
    require_active,
    require_setup,
    require_signup,
    verified_user,
)
from .session import PublicAuthEndpoint, start_session


def require_magic():
    if not magic_enabled():
        raise exceptions.PermissionDenied(
            {"error": "Magic link sign in is disabled."}
        )


def digest(code):
    return salted_hmac("plane.magic", code, algorithm="sha256").hexdigest()


def send_code(email):
    require_magic()
    key = "magic_" + email
    code = "-".join(
        "".join(secrets.choice(string.ascii_lowercase) for _ in range(4))
        for _ in range(3)
    )

    def store(pipe):
        previous = json.loads(pipe.get(key) or "{}")
        attempts = previous.get("current_attempt", -1) + 1
        if attempts >= 4:
            raise exceptions.ValidationError(
                {"error": "Max attempts exhausted. Please try again later."}
            )
        data = {"digest": digest(code), "current_attempt": attempts}
        pipe.multi()
        pipe.set(key, json.dumps(data), ex=600)

    redis_instance().transaction(store, key)
    magic_link.delay(email, key, code, settings.WEB_URL)
    return key


def lookup(request):
    require_setup()
    email = email_from(request)
    user = User.objects.filter(email=email).first()
    if not user:
        require_signup(email)
    else:
        require_active(user)
    return email, user


class EmailCheckEndpoint(PublicAuthEndpoint):
    def post(self, request):
        email, user = lookup(request)
        needs_code = (
            not user
            or user.is_password_autoset
            or config("ENABLE_EMAIL_PASSWORD", "1") != "1"
        )
        if needs_code:
            send_code(email)
        return Response(
            {"is_password_autoset": needs_code, "is_existing": bool(user)}
        )


class MagicGenerateEndpoint(PublicAuthEndpoint):
    def post(self, request):
        email, _ = lookup(request)
        return Response({"key": send_code(email)})


class MagicSignInEndpoint(PublicAuthEndpoint):
    def post(self, request):
        require_setup()
        require_magic()
        token = request.data.get("token")
        key = request.data.get("key")
        if (
            not isinstance(key, str)
            or not isinstance(token, str)
            or not key
            or not token
        ):
            return Response(
                {"error": "User token and key are required"}, status=400
            )
        key = key.strip().lower()
        if not key.startswith("magic_"):
            return Response({"error": "Invalid login key"}, status=400)

        def consume(pipe):
            # WATCH ensures concurrent requests cannot redeem the same code.
            data = json.loads(pipe.get(key) or "{}")
            if not data.get("digest"):
                raise exceptions.ValidationError(
                    {
                        "error": "The magic code/link has expired please try again"
                    }
                )
            if not constant_time_compare(
                data["digest"], digest(token.strip())
            ):
                raise exceptions.ValidationError(
                    {
                        "error": "Your login code was incorrect. Please try again."
                    }
                )
            pipe.multi()
            pipe.delete(key)

        redis_instance().transaction(consume, key)
        email = key[len("magic_") :]
        user, created = verified_user(email)
        return start_session(request, user, "Magic link", created=created)
