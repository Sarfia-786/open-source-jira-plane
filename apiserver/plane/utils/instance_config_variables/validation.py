"""Validate complete groups before storing any part of an admin edit."""

import re
from email.utils import getaddresses
from ipaddress import ip_address

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from rest_framework.exceptions import ValidationError

from plane.license.models import Instance, InstanceConfiguration

from . import SETTINGS, resolve, stored_fields


def smtp_ready(values):
    return bool(
        values["EMAIL_HOST"]
        and values["EMAIL_FROM"]
        and bool(values["EMAIL_HOST_USER"]) == bool(values["EMAIL_HOST_PASSWORD"])
    )


def _host_valid(host):
    try:
        ip_address(host)
        return True
    except ValueError:
        return len(host) <= 253 and all(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
            for part in host.rstrip(".").split(".")
        )


def _email(key, email):
    try:
        validate_email(email)
    except DjangoValidationError:
        raise ValidationError({key: "Enter a valid email address."}) from None


def clean(key, value):
    if key not in SETTINGS or key == "ENABLE_EMAIL_PASSWORD":
        raise ValidationError({"error": "Unknown or read-only setting."})
    if not isinstance(value, str) or len(value) > 4096 or "\x00" in value:
        raise ValidationError({key: "Enter a string of at most 4096 characters."})
    if key == "WORKSPACE_CREATION_ALLOWLIST":
        emails = list(dict.fromkeys(value.lower().replace(",", " ").split()))
        for email in emails:
            _email(key, email)
        return "\n".join(emails)
    if "\n" in value or "\r" in value:
        raise ValidationError({key: "Enter a single line."})
    if key != "EMAIL_HOST_PASSWORD":
        value = value.strip()
    if key in (
        "ENABLE_SIGNUP",
        "ENABLE_MAGIC_LINK_LOGIN",
        "EMAIL_USE_TLS",
    ) and value not in ("0", "1"):
        raise ValidationError({key: "Choose on or off."})
    if key == "WORKSPACE_CREATION" and value not in ("all", "admins", "allowlist"):
        raise ValidationError({key: "Choose a workspace creation policy."})
    if key == "EMAIL_HOST" and value and not _host_valid(value):
        raise ValidationError({key: "Enter a hostname or IP address without a port."})
    if key == "EMAIL_PORT":
        if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
            raise ValidationError({key: "Choose a port from 1 to 65535."})
        return str(int(value))
    if key == "EMAIL_FROM" and value:
        senders = getaddresses([value])
        if len(senders) != 1:
            raise ValidationError({key: "Enter one sender address."})
        _email(key, senders[0][1])
    if (
        key.endswith("_CLIENT_ID")
        and value
        and not re.fullmatch(r"[A-Za-z0-9._:-]{1,512}", value)
    ):
        raise ValidationError({key: "Enter the client ID from your OAuth provider."})
    return value


def _validate_group(changes, previous):
    values = {**previous, **changes}
    if {"GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET"} & changes.keys():
        if bool(values["GITHUB_CLIENT_ID"]) != bool(values["GITHUB_CLIENT_SECRET"]):
            raise ValidationError(
                {"GITHUB_CLIENT_SECRET": "Set or clear both GitHub credentials."}
            )
        if (
            values["GITHUB_CLIENT_ID"] != previous["GITHUB_CLIENT_ID"]
            and "GITHUB_CLIENT_SECRET" not in changes
        ):
            raise ValidationError(
                {"GITHUB_CLIENT_SECRET": "Enter the secret for the new GitHub client."}
            )

    if any(key.startswith("EMAIL_") for key in changes):
        # A saved password may only be reused for the same SMTP destination.
        if (
            previous["EMAIL_HOST_PASSWORD"]
            and "EMAIL_HOST_PASSWORD" not in changes
            and any(
                previous[k] != values[k]
                for k in (
                    "EMAIL_HOST",
                    "EMAIL_PORT",
                    "EMAIL_USE_TLS",
                    "EMAIL_HOST_USER",
                )
            )
        ):
            raise ValidationError(
                {
                    "EMAIL_HOST_PASSWORD": "Re-enter or clear the password when changing the connection."
                }
            )
        if bool(values["EMAIL_HOST_USER"]) != bool(values["EMAIL_HOST_PASSWORD"]):
            raise ValidationError(
                {
                    "EMAIL_HOST_PASSWORD": "Supply both SMTP credentials or clear both for a relay."
                }
            )
        if values["EMAIL_HOST_USER"] and not values["EMAIL_HOST"]:
            raise ValidationError({"EMAIL_HOST": "Enter the SMTP hostname."})
        if values["EMAIL_HOST"] and not values["EMAIL_FROM"]:
            raise ValidationError({"EMAIL_FROM": "Enter a sender address."})

    if (
        "ENABLE_MAGIC_LINK_LOGIN" in values
        and values["ENABLE_MAGIC_LINK_LOGIN"] == "1"
        and not smtp_ready(values)
    ):
        raise ValidationError(
            {
                "ENABLE_MAGIC_LINK_LOGIN": "Configure SMTP before enabling email codes, or disable email codes first."
            }
        )

    if (
        values.get("WORKSPACE_CREATION") == "allowlist"
        and not values["WORKSPACE_CREATION_ALLOWLIST"]
    ):
        raise ValidationError(
            {"WORKSPACE_CREATION_ALLOWLIST": "Add at least one verified email address."}
        )


@transaction.atomic
def save_settings(data):
    if not isinstance(data, dict) or not data:
        raise ValidationError({"error": "Supply a non-empty settings object."})
    changes = {key: clean(key, value) for key, value in data.items()}
    # Serialize edits even when a key has never been seeded.
    Instance.objects.select_for_update().first()
    categories = {SETTINGS[k].category for k in changes}
    keys = {k for k, spec in SETTINGS.items() if spec.category in categories}
    if "SMTP" in categories or "ENABLE_MAGIC_LINK_LOGIN" in changes:
        keys.update(k for k, spec in SETTINGS.items() if spec.category == "SMTP")
        keys.add("ENABLE_MAGIC_LINK_LOGIN")
    else:
        keys.discard("ENABLE_MAGIC_LINK_LOGIN")
    previous = resolve({k: SETTINGS[k].default for k in keys}, reveal=False)
    _validate_group(changes, previous)
    # A later environment change must not send a managed credential to
    # another server or pair it with a different OAuth client.
    if changes.get("EMAIL_HOST_PASSWORD"):
        for name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_PORT", "EMAIL_USE_TLS"):
            changes.setdefault(name, previous[name])
    if changes.get("GITHUB_CLIENT_SECRET"):
        changes.setdefault("GITHUB_CLIENT_ID", previous["GITHUB_CLIENT_ID"])
    for key, value in changes.items():
        InstanceConfiguration.objects.update_or_create(
            key=key, defaults={**stored_fields(key, value), "is_managed": True}
        )
