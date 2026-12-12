import os
import uuid

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from rest_framework import exceptions

from plane.db.models import User
from plane.license.models import Instance
from plane.license.utils.instance_value import get_configuration_value
from .invitations import invitations


def require_setup():
    if not Instance.objects.filter(is_setup_done=True).exists():
        raise exceptions.ValidationError(
            {"error": "Instance is not configured"}
        )


def config(key, default=None):
    (value,) = get_configuration_value(
        [{"key": key, "default": os.environ.get(key, default)}]
    )
    return value


def require_signup(email):
    if config("ENABLE_SIGNUP", "1") != "1" and not any(
        invites.exists() for invites in invitations(email)
    ):
        raise exceptions.PermissionDenied(
            {
                "error": "New account creation is disabled. Please contact your site administrator"
            }
        )


def email_from(request):
    email = request.data.get("email")
    email = email.strip().lower() if isinstance(email, str) else ""
    try:
        validate_email(email)
    except ValidationError:
        raise exceptions.ValidationError(
            {"error": "Please provide a valid email address."}
        )
    if len(email) > 255:
        raise exceptions.ValidationError(
            {"error": "Email address is too long."}
        )
    return email


def require_active(user):
    if not user.is_active or user.is_bot:
        raise exceptions.PermissionDenied({"error": "Account is disabled."})


def magic_enabled():
    return bool(
        config("ENABLE_MAGIC_LINK_LOGIN", "0") == "1"
        and config("EMAIL_HOST_USER")
        and config("EMAIL_HOST_PASSWORD")
    )


def verified_user(email, **profile):
    user = User.objects.filter(email=email).first()
    created = False
    if not user:
        require_signup(email)
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                **profile,
                "username": uuid.uuid4().hex,
                "password": make_password(None),
                "is_password_autoset": True,
                "is_email_verified": True,
            },
        )
    require_active(user)
    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
    return user, created
