# Python imports
import os

# Django imports
from django.conf import settings

# Module imports
from plane.license.models import Instance
from plane.utils.instance_config_variables import SETTINGS, resolve
from plane.utils.instance_config_variables.validation import smtp_ready


def get_configuration_value(keys):
    values = resolve({item["key"]: item.get("default") for item in keys})
    return tuple(values[item["key"]] for item in keys)


def get_posthog_configuration():
    if (
        not settings.POSTHOG_ENABLED
        or not Instance.objects.filter(
            is_setup_done=True, is_telemetry_enabled=True
        ).exists()
    ):
        return None, None

    api_key, host = get_configuration_value(
        [
            {"key": "POSTHOG_API_KEY", "default": os.environ.get("POSTHOG_API_KEY")},
            {"key": "POSTHOG_HOST", "default": os.environ.get("POSTHOG_HOST")},
        ]
    )
    api_key = (api_key or "").strip()
    host = (host or "").strip()
    return (api_key, host) if api_key and host else (None, None)


def get_email_configuration():
    return get_configuration_value(
        [
            {
                "key": "EMAIL_HOST",
                "default": os.environ.get("EMAIL_HOST"),
            },
            {
                "key": "EMAIL_HOST_USER",
                "default": os.environ.get("EMAIL_HOST_USER"),
            },
            {
                "key": "EMAIL_HOST_PASSWORD",
                "default": os.environ.get("EMAIL_HOST_PASSWORD"),
            },
            {
                "key": "EMAIL_PORT",
                "default": os.environ.get("EMAIL_PORT", "587"),
            },
            {
                "key": "EMAIL_USE_TLS",
                "default": os.environ.get("EMAIL_USE_TLS", "1"),
            },
            {
                "key": "EMAIL_FROM",
                "default": os.environ.get(
                    "EMAIL_FROM", "Open Source Jira Plane <noreply@example.com>"
                ),
            },
        ]
    )


def email_codes_enabled():
    names = (
        "ENABLE_MAGIC_LINK_LOGIN",
        "EMAIL_HOST",
        "EMAIL_FROM",
        "EMAIL_HOST_USER",
        "EMAIL_HOST_PASSWORD",
    )
    values = resolve({key: SETTINGS[key].default for key in names}, reveal=False)
    return values["ENABLE_MAGIC_LINK_LOGIN"] == "1" and smtp_ready(values)
