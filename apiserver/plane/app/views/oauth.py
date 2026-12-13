import uuid

import requests
from django.utils import timezone
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_auth_request
from google.oauth2 import id_token
from rest_framework import exceptions, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from plane.bgtasks.event_tracking_task import auth_events
from plane.db.models import (
    ProjectMember,
    ProjectMemberInvite,
    SocialLoginConnection,
    User,
    WorkspaceMember,
    WorkspaceMemberInvite,
)
from plane.license.models import Instance
from plane.license.utils.instance_value import get_configuration_value

from .base import BaseAPIView


def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return (
        str(refresh.access_token),
        str(refresh),
    )


def validate_google_token(token, client_id):
    try:
        id_info = id_token.verify_oauth2_token(
            token, google_auth_request.Request(), client_id
        )
    except (GoogleAuthError, ValueError, requests.RequestException) as exc:
        raise exceptions.AuthenticationFailed(
            "Could not verify Google sign-in."
        ) from exc
    if id_info.get("email_verified") is not True:
        raise exceptions.AuthenticationFailed("Google email is not verified.")
    return {
        "email": id_info.get("email"),
        "first_name": id_info.get("given_name") or "",
        "last_name": id_info.get("family_name") or "",
    }


def get_access_token(request_token: str, client_id: str, client_secret: str) -> str:
    response = requests.post(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": request_token,
        },
        headers={"Accept": "application/json"},
        timeout=10,
        allow_redirects=False,
    )
    response.raise_for_status()
    token = response.json().get("access_token")
    if not isinstance(token, str) or not token:
        raise exceptions.AuthenticationFailed("GitHub could not verify the code.")
    return token


def get_user_data(access_token: str) -> dict:
    headers = {"Authorization": f"token {access_token}"}
    resp = requests.get(
        url="https://api.github.com/user",
        headers=headers,
        timeout=10,
        allow_redirects=False,
    )

    resp.raise_for_status()
    user_data = resp.json()

    response = requests.get(
        url="https://api.github.com/user/emails",
        headers=headers,
        timeout=10,
        allow_redirects=False,
    )
    response.raise_for_status()

    user_data["email"] = next(
        (
            item["email"]
            for item in response.json()
            if item.get("primary") is True and item.get("verified") is True
        ),
        None,
    )
    return user_data


class OauthEndpoint(BaseAPIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        try:
            # Check if instance is registered or not
            instance = Instance.objects.first()
            if instance is None or not instance.is_setup_done:
                return Response(
                    {"error": "Instance is not configured"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            medium = request.data.get("medium", False)
            id_token = request.data.get("credential", False)
            client_id = request.data.get("clientId", False)

            if (
                medium not in ("google", "github")
                or not isinstance(id_token, str)
                or not id_token
            ):
                return Response(
                    {"error": "Choose a configured login provider."}, status=400
                )

            # Never trust a browser-supplied audience or combine a stale
            # client ID with a newly rotated server credential.
            if medium == "google":
                audiences = get_configuration_value(
                    [
                        {"key": key}
                        for key in (
                            "GOOGLE_CLIENT_ID",
                            "GOOGLE_SERVER_CLIENT_ID",
                            "GOOGLE_IOS_CLIENT_ID",
                        )
                    ]
                )
                if not client_id or client_id not in audiences:
                    return Response(
                        {"error": "Google client is not configured."}, status=400
                    )
                data = validate_google_token(id_token, client_id)
            else:
                configured_id, secret = get_configuration_value(
                    [{"key": "GITHUB_CLIENT_ID"}, {"key": "GITHUB_CLIENT_SECRET"}]
                )
                if not configured_id or not secret or client_id != configured_id:
                    return Response(
                        {"error": "GitHub client is not configured."}, status=400
                    )
                access_token = get_access_token(id_token, configured_id, secret)
                data = get_user_data(access_token)

            email = (data.get("email") or "").strip().lower()
            if "@" not in email:
                return Response(
                    {"error": "A verified provider email is required."}, status=400
                )
            user = User.objects.get(email=email)
            if not user.is_active or user.is_bot:
                return Response({"error": "This account cannot sign in."}, status=403)
            user.last_active = timezone.now()
            user.last_login_time = timezone.now()
            user.last_login_ip = request.META.get("REMOTE_ADDR", "")
            user.last_login_medium = "oauth"
            user.last_login_uagent = request.META.get("HTTP_USER_AGENT", "")
            user.is_email_verified = True
            user.save()

            # Check if user has any accepted invites for workspace and add them to workspace
            workspace_member_invites = WorkspaceMemberInvite.objects.filter(
                email=user.email, accepted=True
            )

            WorkspaceMember.objects.bulk_create(
                [
                    WorkspaceMember(
                        workspace_id=workspace_member_invite.workspace_id,
                        member=user,
                        role=workspace_member_invite.role,
                    )
                    for workspace_member_invite in workspace_member_invites
                ],
                ignore_conflicts=True,
            )

            # Check if user has any project invites
            project_member_invites = ProjectMemberInvite.objects.filter(
                email=user.email, accepted=True
            )

            # Add user to workspace
            WorkspaceMember.objects.bulk_create(
                [
                    WorkspaceMember(
                        workspace_id=project_member_invite.workspace_id,
                        role=project_member_invite.role
                        if project_member_invite.role in [5, 10, 15]
                        else 15,
                        member=user,
                        created_by_id=project_member_invite.created_by_id,
                    )
                    for project_member_invite in project_member_invites
                ],
                ignore_conflicts=True,
            )

            # Now add the users to project
            ProjectMember.objects.bulk_create(
                [
                    ProjectMember(
                        workspace_id=project_member_invite.workspace_id,
                        role=project_member_invite.role
                        if project_member_invite.role in [5, 10, 15]
                        else 15,
                        member=user,
                        created_by_id=project_member_invite.created_by_id,
                    )
                    for project_member_invite in project_member_invites
                ],
                ignore_conflicts=True,
            )
            # Delete all the invites
            workspace_member_invites.delete()
            project_member_invites.delete()

            SocialLoginConnection.objects.update_or_create(
                medium=medium,
                extra_data={},
                user=user,
                defaults={
                    "token_data": None,
                    "last_login_at": timezone.now(),
                },
            )

            # Send event
            auth_events.delay(
                user=user.id,
                email=email,
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                ip=request.META.get("REMOTE_ADDR", ""),
                event_name="Sign in",
                medium=medium.upper(),
                first_time=False,
            )

            access_token, refresh_token = get_tokens_for_user(user)

            data = {
                "access_token": access_token,
                "refresh_token": refresh_token,
            }
            return Response(data, status=status.HTTP_200_OK)

        except (requests.RequestException, ValueError):
            return Response(
                {"error": "Could not verify the provider response."}, status=400
            )
        except User.DoesNotExist:
            (ENABLE_SIGNUP,) = get_configuration_value(
                [{"key": "ENABLE_SIGNUP", "default": "1"}]
            )
            if (
                ENABLE_SIGNUP == "0"
                and not WorkspaceMemberInvite.objects.filter(
                    email=email,
                ).exists()
            ):
                return Response(
                    {
                        "error": "New account creation is disabled. Please contact your site administrator"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user = User.objects.create(
                username=uuid.uuid4().hex,
                email=email,
                mobile_number=uuid.uuid4().hex,
                first_name=data.get("first_name", ""),
                last_name=data.get("last_name", ""),
                is_email_verified=True,
                is_password_autoset=True,
            )

            user.set_password(uuid.uuid4().hex)
            user.last_active = timezone.now()
            user.last_login_time = timezone.now()
            user.last_login_ip = request.META.get("REMOTE_ADDR", "")
            user.last_login_medium = "oauth"
            user.last_login_uagent = request.META.get("HTTP_USER_AGENT", "")
            user.token_updated_at = timezone.now()
            user.save()

            # Check if user has any accepted invites for workspace and add them to workspace
            workspace_member_invites = WorkspaceMemberInvite.objects.filter(
                email=user.email, accepted=True
            )

            WorkspaceMember.objects.bulk_create(
                [
                    WorkspaceMember(
                        workspace_id=workspace_member_invite.workspace_id,
                        member=user,
                        role=workspace_member_invite.role,
                    )
                    for workspace_member_invite in workspace_member_invites
                ],
                ignore_conflicts=True,
            )

            # Check if user has any project invites
            project_member_invites = ProjectMemberInvite.objects.filter(
                email=user.email, accepted=True
            )

            # Add user to workspace
            WorkspaceMember.objects.bulk_create(
                [
                    WorkspaceMember(
                        workspace_id=project_member_invite.workspace_id,
                        role=project_member_invite.role
                        if project_member_invite.role in [5, 10, 15]
                        else 15,
                        member=user,
                        created_by_id=project_member_invite.created_by_id,
                    )
                    for project_member_invite in project_member_invites
                ],
                ignore_conflicts=True,
            )

            # Now add the users to project
            ProjectMember.objects.bulk_create(
                [
                    ProjectMember(
                        workspace_id=project_member_invite.workspace_id,
                        role=project_member_invite.role
                        if project_member_invite.role in [5, 10, 15]
                        else 15,
                        member=user,
                        created_by_id=project_member_invite.created_by_id,
                    )
                    for project_member_invite in project_member_invites
                ],
                ignore_conflicts=True,
            )
            # Delete all the invites
            workspace_member_invites.delete()
            project_member_invites.delete()

            # Send event
            auth_events.delay(
                user=user.id,
                email=email,
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                ip=request.META.get("REMOTE_ADDR", ""),
                event_name="Sign up",
                medium=medium.upper(),
                first_time=True,
            )

            SocialLoginConnection.objects.update_or_create(
                medium=medium,
                extra_data={},
                user=user,
                defaults={
                    "token_data": None,
                    "last_login_at": timezone.now(),
                },
            )

            access_token, refresh_token = get_tokens_for_user(user)
            data = {
                "access_token": access_token,
                "refresh_token": refresh_token,
            }

            return Response(data, status=status.HTTP_201_CREATED)
