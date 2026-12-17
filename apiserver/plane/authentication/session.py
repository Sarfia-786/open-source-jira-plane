from django.conf import settings
from django.contrib.auth import login, logout
from django.middleware.csrf import get_token, rotate_token
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from plane.app.views.base import BaseAPIView
from plane.bgtasks.event_tracking_task import auth_events
from plane.db.models import User

from .policy import require_active
from .backend import LoginAuthentication
from .invitations import apply_invitations, verified_invitation


class PublicAuthEndpoint(BaseAPIView):
    authentication_classes = (LoginAuthentication,)
    permission_classes = (AllowAny,)


def session_response(request, **data):
    response = Response({**data, "csrf_token": get_token(request._request)})
    add_never_cache_headers(response)
    for name in ("accessToken", "refreshToken"):
        if name in request.COOKIES:
            response.delete_cookie(name)
    return response


class CsrfEndpoint(PublicAuthEndpoint):
    def get(self, request):
        user = (
            {"id": str(request.user.pk)}
            if request.user.is_authenticated
            else None
        )
        return session_response(request, user=user)


def start_session(request, user, medium, *, created=False):
    require_active(user)
    if not user.is_email_verified and verified_invitation(request, user.email):
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
    request.session.pop("signup_invitation", None)
    if user.is_email_verified:
        apply_invitations(user)
    now = timezone.now()
    # In a single container every hop can be loopback. ASGI can then
    # supply a null client address after removing trusted proxy hops.
    User.objects.filter(pk=user.pk).update(
        last_active=now,
        last_login_time=now,
        last_login_medium=medium,
        last_login_ip=request.META.get("REMOTE_ADDR") or "",
        last_login_uagent=request.META.get("HTTP_USER_AGENT", ""),
    )
    # Reauthentication must also replace a session for the same user.
    if request.user.is_authenticated:
        request.session.flush()
    login(request._request, user)
    if settings.POSTHOG_ENABLED:
        auth_events.delay(
            user=user.id,
            email=user.email,
            user_agent=request.META.get("HTTP_USER_AGENT"),
            ip=request.META.get("REMOTE_ADDR"),
            event_name="Sign up" if created else "Sign in",
            medium=medium,
            first_time=created,
        )
    return session_response(
        request, user={"id": str(user.pk), "email": user.email}
    )


class SignOutEndpoint(PublicAuthEndpoint):
    def post(self, request):
        if request.user.is_authenticated:
            User.objects.filter(pk=request.user.pk).update(
                last_logout_time=timezone.now(),
                last_logout_ip=request.META.get("REMOTE_ADDR") or "",
            )
        logout(request._request)
        rotate_token(request._request)
        return session_response(request, message="success")
