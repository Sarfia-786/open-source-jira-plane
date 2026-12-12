import uuid

from django.conf import settings
from django.contrib.auth import authenticate, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import exceptions
from rest_framework.response import Response

from plane.app.serializers import (
    ChangePasswordSerializer,
    ResetPasswordSerializer,
    UserMeSerializer,
)
from plane.app.views.base import BaseAPIView
from plane.bgtasks.forgot_password_task import forgot_password
from plane.db.models import User

from .invitations import invitations, verified_invitation
from .policy import (
    config,
    email_from,
    magic_enabled,
    require_setup,
    require_signup,
)
from .session import PublicAuthEndpoint, start_session


def set_password(user, password):
    if not isinstance(password, str) or not password.strip():
        raise exceptions.ValidationError({"error": "A password is required."})
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise exceptions.ValidationError({"error": exc.messages[0]})
    user.set_password(password)
    user.is_password_autoset = False


def require_password_login():
    require_setup()
    if config("ENABLE_EMAIL_PASSWORD", "1") != "1":
        raise exceptions.PermissionDenied(
            {"error": "Password login is disabled."}
        )


class SignInEndpoint(PublicAuthEndpoint):
    def post(self, request):
        require_password_login()
        email = email_from(request)
        password = request.data.get("password")
        if not isinstance(password, str) or not password:
            return Response(
                {"error": "Both email and password are required"}, status=400
            )
        user = authenticate(request._request, email=email, password=password)
        if user is None or user.is_bot:
            return Response(
                {
                    "error": "Sorry, we could not find a user with the provided credentials. Please try again."
                },
                status=403,
            )
        return start_session(request, user, "Email")


class SignUpEndpoint(PublicAuthEndpoint):
    @transaction.atomic
    def post(self, request):
        require_password_login()
        email = email_from(request)
        require_signup(email)
        if magic_enabled():
            return Response(
                {"error": "Verify your email with a login code."}, status=400
            )
        user = User(email=email, username=uuid.uuid4().hex)
        set_password(user, request.data.get("password"))
        verified = verified_invitation(request, email)
        if not verified and any(qs.exists() for qs in invitations(email)):
            raise exceptions.PermissionDenied(
                {
                    "error": "Accept the invitation from your email in this browser first."
                }
            )
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": user.username,
                "password": user.password,
                "is_email_verified": verified,
            },
        )
        if not created:
            return Response(
                {"error": "User with this email already exists"}, status=400
            )
        return start_session(request, user, "Email", created=True)


class ForgotPasswordEndpoint(PublicAuthEndpoint):
    def post(self, request):
        require_password_login()
        email = email_from(request)
        user = User.objects.filter(
            email=email, is_active=True, is_bot=False
        ).first()
        if user:
            forgot_password.delay(
                user.first_name,
                user.email,
                urlsafe_base64_encode(str(user.pk).encode()),
                default_token_generator.make_token(user),
                settings.WEB_URL,
            )
        return Response({"message": "Check your email to reset your password"})


class ResetPasswordEndpoint(PublicAuthEndpoint):
    @transaction.atomic
    def post(self, request, uidb64, token):
        require_password_login()
        try:
            user_id = uuid.UUID(urlsafe_base64_decode(uidb64).decode())
            user = User.objects.select_for_update().get(
                pk=user_id, is_active=True, is_bot=False
            )
        except (ValueError, UnicodeError, ValidationError, User.DoesNotExist):
            user = None

        if not user or not default_token_generator.check_token(user, token):
            return Response({"error": "Token is invalid"}, status=401)

        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        set_password(user, serializer.validated_data["new_password"])
        user.is_email_verified = True
        user.save(
            update_fields=[
                "password",
                "is_password_autoset",
                "is_email_verified",
            ]
        )
        return start_session(request, user, "Password reset")


def change_password(request, password):
    set_password(request.user, password)
    request.user.save(update_fields=["password", "is_password_autoset"])
    # Rotate this session and invalidate the old password hash in all others.
    update_session_auth_hash(request._request, request.user)


class ChangePasswordEndpoint(BaseAPIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(
            serializer.validated_data["old_password"]
        ):
            return Response(
                {"error": "Old password is not correct"}, status=400
            )
        change_password(request, serializer.validated_data["new_password"])
        return Response({"message": "Password updated successfully"})


class SetUserPasswordEndpoint(BaseAPIView):
    def post(self, request):
        if not request.user.is_password_autoset:
            return Response(
                {
                    "error": "Your password is already set. Change it from your profile."
                },
                status=400,
            )
        change_password(request, request.data.get("password"))
        return Response(UserMeSerializer(request.user).data)
