# Python imports
import os

# Django imports
from django.conf import settings

# Module imports
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data


# Helper function to return value from the passed key
def get_configuration_value(keys):
    environment_list = []
    if settings.SKIP_ENV_VAR:
        # Get the configurations
        instance_configuration = InstanceConfiguration.objects.values(
            "key", "value", "is_encrypted"
        )

        for key in keys:
            for item in instance_configuration:
                if key.get("key") == item.get("key"):
                    if item.get("is_encrypted", False):
                        environment_list.append(
                            decrypt_data(item.get("value"))
                        )
                    else:
                        environment_list.append(item.get("value"))

                    break
            else:
                environment_list.append(key.get("default"))
    else:
        # Get the configuration from os
        for key in keys:
            environment_list.append(
                os.environ.get(key.get("key"), key.get("default"))
            )

    return tuple(environment_list)


def get_posthog_configuration():
    if not settings.POSTHOG_ENABLED:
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
                "default": os.environ.get("EMAIL_PORT", 587),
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
