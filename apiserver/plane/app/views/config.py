import os

from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from plane.license.utils.instance_value import get_posthog_configuration
from plane.utils.instance_config_variables import SETTINGS, resolve
from plane.utils.instance_config_variables.validation import smtp_ready

from .base import BaseAPIView


def public_config(*, mobile=False):
    # Request fields by name rather than serializing configuration rows. The
    # client needs only a presence check for credentials, never their contents.
    keys = (
        "GOOGLE_CLIENT_ID",
        "GOOGLE_SERVER_CLIENT_ID",
        "GOOGLE_IOS_CLIENT_ID",
        "GITHUB_CLIENT_ID",
        "GITHUB_CLIENT_SECRET",
        "GITHUB_APP_NAME",
        "EMAIL_HOST",
        "EMAIL_HOST_USER",
        "EMAIL_HOST_PASSWORD",
        "EMAIL_FROM",
        "ENABLE_MAGIC_LINK_LOGIN",
        "ENABLE_EMAIL_PASSWORD",
        "SLACK_CLIENT_ID",
        "UNSPLASH_ACCESS_KEY",
        "OPENAI_API_KEY",
    )
    values = resolve({key: SETTINGS[key].default for key in keys}, reveal=False)
    smtp = smtp_ready(values)
    api_key, host = get_posthog_configuration()
    data = {
        "google_client_id": values["GOOGLE_CLIENT_ID"]
        if values["GOOGLE_CLIENT_ID"] not in ("", '""')
        else None,
        "magic_login": smtp and values["ENABLE_MAGIC_LINK_LOGIN"] == "1",
        "email_password_login": values["ENABLE_EMAIL_PASSWORD"] == "1",
        "is_smtp_configured": smtp,
        "posthog_api_key": api_key,
        "posthog_host": host,
        "has_unsplash_configured": bool(values["UNSPLASH_ACCESS_KEY"]),
        "has_openai_configured": bool(values["OPENAI_API_KEY"]),
        "file_size_limit": float(os.environ.get("FILE_SIZE_LIMIT", "5242880")),
    }
    if mobile:
        data["google_server_client_id"] = values["GOOGLE_SERVER_CLIENT_ID"] or None
        data["google_ios_client_id"] = (values["GOOGLE_IOS_CLIENT_ID"] or "")[
            ::-1
        ] or None
    else:
        data["github_client_id"] = (
            (values["GITHUB_CLIENT_ID"] or None)
            if values["GITHUB_CLIENT_SECRET"]
            else None
        )
        data["github_app_name"] = values["GITHUB_APP_NAME"] or None
        data["slack_client_id"] = values["SLACK_CLIENT_ID"] or None
    return data


class ConfigurationEndpoint(BaseAPIView):
    permission_classes = (AllowAny,)
    mobile = False

    def get(self, request):
        return Response(
            public_config(mobile=self.mobile), headers={"Cache-Control": "no-store"}
        )


class MobileConfigurationEndpoint(ConfigurationEndpoint):
    mobile = True
