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
    names = (
        "EMAIL_HOST",
        "EMAIL_HOST_USER",
        "EMAIL_HOST_PASSWORD",
        "EMAIL_PORT",
        "EMAIL_USE_TLS",
        "EMAIL_FROM",
    )
    values = resolve({key: SETTINGS[key].default for key in names})
    return tuple(values[key] or "" for key in names)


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
