import os
import uuid

from django.conf import settings
from django.core.mail import get_connection
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from plane.authentication.policy import email_from
from plane.authentication.password import set_password
from plane.authentication.session import PublicAuthEndpoint, start_session

from plane.app.views import BaseAPIView
from plane.db.models import User
from plane.license.api.permissions import InstanceAdminPermission
from plane.license.api.serializers import InstanceAdminSerializer, InstanceSerializer
from plane.license.models import Instance, InstanceAdmin
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.instance_config_variables import configuration_snapshot
from plane.utils.instance_config_variables.validation import save_settings


def instance_info(instance):
    if not instance:
        return {"is_activated": False, "is_setup_done": False}
    return {
        **InstanceSerializer(instance).data,
        "is_activated": True,
        "telemetry_available": bool(
            settings.POSTHOG_ENABLED
            and os.environ.get("POSTHOG_API_KEY", "").strip()
            and os.environ.get("POSTHOG_HOST", "").strip()
        ),
    }


class InstanceEndpoint(BaseAPIView):
    def get_permissions(self):
        if self.request.method == "PATCH":
            return [InstanceAdminPermission()]
        return [AllowAny()]

    def get(self, request):
        return Response(instance_info(Instance.objects.first()))

    @transaction.atomic
    def patch(self, request):
        instance = Instance.objects.select_for_update().first()
        if not isinstance(request.data, dict) or request.data.keys() - {
            "instance_name",
            "is_telemetry_enabled",
        }:
            return Response({"error": "Unknown instance setting."}, status=400)
        serializer = InstanceSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(instance_info(serializer.save()))


class InstanceAdminEndpoint(BaseAPIView):
    permission_classes = (InstanceAdminPermission,)

    @transaction.atomic
    def post(self, request):
        if (
            not isinstance(request.data, dict)
            or str(request.data.get("role", 20)) != "20"
        ):
            return Response({"error": "Invalid instance admin role."}, status=400)
        email = request.data.get("email")
        if not isinstance(email, str) or not email.strip():
            return Response({"error": "Email is required."}, status=400)
        instance = Instance.objects.select_for_update().first()
        user = get_object_or_404(
            User, email=email.strip().lower(), is_active=True, is_bot=False
        )
        admin, created = InstanceAdmin.objects.update_or_create(
            instance=instance, user=user, defaults={"role": 20}
        )
        return Response(
            InstanceAdminSerializer(admin).data, status=201 if created else 200
        )

    def get(self, request):
        admins = InstanceAdmin.objects.filter(
            instance=Instance.objects.first()
        ).select_related("user")
        return Response(InstanceAdminSerializer(admins, many=True).data)

    @transaction.atomic
    def delete(self, request, pk):
        instance = Instance.objects.select_for_update().first()
        admins = InstanceAdmin.objects.filter(instance=instance)
        admin = get_object_or_404(admins, pk=pk)
        if (
            not admins.exclude(pk=pk)
            .filter(role=20, user__is_active=True, user__is_bot=False)
            .exists()
        ):
            return Response(
                {"error": "Keep at least one active instance admin."}, status=400
            )
        admin.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InstanceConfigurationEndpoint(BaseAPIView):
    permission_classes = (InstanceAdminPermission,)

    def get(self, request):
        return Response(configuration_snapshot(), headers={"Cache-Control": "no-store"})

    def patch(self, request):
        save_settings(request.data)
        return self.get(request)


class SMTPCheckEndpoint(BaseAPIView):
    permission_classes = (InstanceAdminPermission,)

    def post(self, request):
        # Only connect to the saved destination. Do not send an email.
        host, username, password, port, tls, sender = get_email_configuration()
        if not host or not sender:
            return Response(
                {"error": "Save SMTP settings before checking the connection."},
                status=400,
            )
        try:
            with get_connection(
                host=host,
                port=int(port),
                username=username,
                password=password,
                use_tls=tls == "1",
                timeout=6,
            ):
                pass
        except (OSError, ValueError, TypeError):
            return Response(
                {
                    "error": "SMTP connection failed. Check the hostname, port, TLS and credentials."
                },
                status=400,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class InstanceAdminSignInEndpoint(PublicAuthEndpoint):
    @transaction.atomic
    def post(self, request):
        # Only one request can claim the initial admin account.
        instance = Instance.objects.select_for_update().first()
        if not instance:
            return Response({"error": "Instance is not configured"}, status=400)
        if instance.is_setup_done or InstanceAdmin.objects.exists():
            return Response(
                {"error": "Admin for this instance is already registered"},
                status=400,
            )
        email = email_from(request)
        password = request.data.get("password")
        user = User.objects.filter(email=email).first()
        if user:
            if (
                not user.is_active
                or user.is_bot
                or not isinstance(password, str)
                or not user.check_password(password)
            ):
                return Response({"error": "Invalid credentials"}, status=403)
        else:
            user = User(email=email, username=uuid.uuid4().hex)
            set_password(user, password)
            user.save()
        InstanceAdmin.objects.create(user=user, instance=instance)
        instance.is_setup_done = True
        instance.save(update_fields=["is_setup_done"])
        return start_session(request, user, "Instance setup")


class SignUpScreenVisitedEndpoint(PublicAuthEndpoint):
    def post(self, request):
        instance = Instance.objects.first()
        if instance is None:
            return Response(
                {"error": "Instance is not configured"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.is_signup_screen_visited = True
        instance.save()
        return Response(status=status.HTTP_204_NO_CONTENT)
