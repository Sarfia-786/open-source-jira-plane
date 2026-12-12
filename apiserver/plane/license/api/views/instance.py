import os
import uuid

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import get_connection
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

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
        email = request.data.get("email")
        if not isinstance(email, str) or not email.strip():
            return Response({"error": "Email is required."}, status=400)
        instance = Instance.objects.select_for_update().first()
        user = get_object_or_404(
            User, email=email.strip().lower(), is_active=True, is_bot=False
        )
        admin, created = InstanceAdmin.objects.get_or_create(
            instance=instance, user=user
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
            .filter(role__gte=15, user__is_active=True)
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


class InstanceAdminSignInEndpoint(BaseAPIView):
    permission_classes = (AllowAny,)

    @transaction.atomic
    def post(self, request):
        # Both registration and completion must hold the same lock.
        instance = Instance.objects.select_for_update().first()
        if instance is None:
            return Response({"error": "Instance is not configured."}, status=400)
        if (
            instance.is_setup_done
            or InstanceAdmin.objects.filter(instance=instance).exists()
        ):
            return Response(
                {"error": "The first admin is already registered."}, status=409
            )
        email = request.data.get("email")
        password = request.data.get("password")
        if not isinstance(email, str) or not isinstance(password, str) or not password:
            return Response({"error": "Email and password are required."}, status=400)
        email = email.strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            return Response({"error": "Enter a valid email address."}, status=400)

        user = User.objects.filter(email=email).first()
        if user:
            if not user.is_active or user.is_bot or not user.check_password(password):
                return Response({"error": "Invalid account or password."}, status=403)
        else:
            user = User(
                email=email, username=uuid.uuid4().hex, is_password_autoset=False
            )
            try:
                validate_password(password, user)
            except ValidationError as error:
                return Response({"error": " ".join(error.messages)}, status=400)
            user.set_password(password)

        user.last_active = user.last_login_time = user.token_updated_at = timezone.now()
        user.last_login_ip = request.META.get("REMOTE_ADDR", "")
        user.last_login_uagent = request.META.get("HTTP_USER_AGENT", "")
        user.save()
        InstanceAdmin.objects.create(user=user, instance=instance)
        instance.is_setup_done = True
        instance.save(update_fields=["is_setup_done", "updated_at"])
        refresh = RefreshToken.for_user(user)
        return Response(
            {"access_token": str(refresh.access_token), "refresh_token": str(refresh)},
            headers={"Cache-Control": "no-store"},
        )


class SignUpScreenVisitedEndpoint(BaseAPIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        instance = Instance.objects.first()
        if instance is None:
            return Response({"error": "Instance is not configured."}, status=400)
        instance.is_signup_screen_visited = True
        instance.save(update_fields=["is_signup_screen_visited"])
        return Response(status=status.HTTP_204_NO_CONTENT)
