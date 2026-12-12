"""One allowlist for initial seeding, live lookups and God Mode edits."""

import os
from dataclasses import dataclass

from django.conf import settings

from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data


@dataclass(frozen=True)
class Setting:
    category: str
    default: str = ""
    secret: bool = False


SETTINGS = {
    "ENABLE_SIGNUP": Setting("AUTHENTICATION", "1"),
    "ENABLE_EMAIL_PASSWORD": Setting("AUTHENTICATION", "1"),
    "ENABLE_MAGIC_LINK_LOGIN": Setting("AUTHENTICATION", "0"),
    "GOOGLE_CLIENT_ID": Setting("GOOGLE"),
    "GOOGLE_SERVER_CLIENT_ID": Setting("GOOGLE"),
    "GOOGLE_IOS_CLIENT_ID": Setting("GOOGLE"),
    "GITHUB_CLIENT_ID": Setting("GITHUB"),
    "GITHUB_CLIENT_SECRET": Setting("GITHUB", secret=True),
    "EMAIL_HOST": Setting("SMTP"),
    "EMAIL_HOST_USER": Setting("SMTP"),
    "EMAIL_HOST_PASSWORD": Setting("SMTP", secret=True),
    "EMAIL_PORT": Setting("SMTP", "587"),
    "EMAIL_FROM": Setting("SMTP", "Open Source Jira Plane <noreply@example.com>"),
    "EMAIL_USE_TLS": Setting("SMTP", "1"),
    "WORKSPACE_CREATION": Setting("WORKSPACE", "all"),
    "WORKSPACE_CREATION_ALLOWLIST": Setting("WORKSPACE"),
    "OPENAI_API_KEY": Setting("OPENAI", secret=True),
    "GPT_ENGINE": Setting("OPENAI", "gpt-3.5-turbo"),
    "UNSPLASH_ACCESS_KEY": Setting("UNSPLASH", secret=True),
    "GITHUB_APP_NAME": Setting("INTEGRATIONS"),
    "SLACK_CLIENT_ID": Setting("INTEGRATIONS"),
}


def initial_value(key):
    return os.environ.get(key, SETTINGS[key].default)


def stored_fields(key, value):
    spec = SETTINGS[key]
    return {
        "category": spec.category,
        "is_encrypted": spec.secret,
        "value": encrypt_data(value) if spec.secret else value,
    }


def resolve(defaults, *, reveal=True):
    """Read a snapshot for just these keys. Explicit edits supersede launch defaults."""
    rows = InstanceConfiguration.objects.filter(key__in=defaults).in_bulk(
        field_name="key"
    )
    values = {}
    for key, default in defaults.items():
        row = rows.get(key)
        if row and (row.is_managed or settings.SKIP_ENV_VAR):
            value = row.value
            if reveal and row.is_encrypted:
                value = decrypt_data(value)
        else:
            value = os.environ.get(key, default)
        values[key] = value
    return values


def configuration_snapshot():
    # Do not even decrypt credentials to render an admin page.
    values = resolve({k: s.default for k, s in SETTINGS.items()}, reveal=False)
    return [
        {
            "key": key,
            "category": spec.category,
            "value": "" if spec.secret else values[key] or "",
            "is_encrypted": spec.secret,
            "configured": bool(values[key]),
        }
        for key, spec in SETTINGS.items()
    ]
