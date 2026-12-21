"""Centralized fail-closed server-side auth, tenant isolation & RBAC guard.

Enforces:
- Real credential extraction ONLY: API key (exact Plane token lookup), signed Bearer
  HMAC-SHA256 token (using validated env/settings secret), or authenticated
  Django session + WorkspaceMember DB membership.
- Never trusts raw spoofable identity/role headers (x-tenant-id, x-actor-id,
  x-actor-roles, x-actor-permissions).
- Fail-closed 401 UNAUTHENTICATED, 403 TENANT_MISMATCH /
  TENANT_HEADER_MISMATCH, 403 FORBIDDEN_ROLE.
- JSON error responses with Cache-Control: no-store.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Optional, Sequence

from django.conf import settings
from django.http import JsonResponse

SPOOFABLE_IDENTITY_HEADERS = frozenset(
    {
        "x-tenant-id",
        "x-actor-id",
        "x-actor-roles",
        "x-actor-permissions",
    }
)

ROLE_RANK = {
    "guest": 5,
    "viewer": 10,
    "member": 15,
    "admin": 20,
    "owner": 25,
}

PLANE_NUMERIC_ROLE_MAP = {
    5: "guest",
    10: "viewer",
    15: "member",
    20: "admin",
    25: "owner",
}


class AuthError(Exception):
    """Structured fail-closed auth/authz error."""

    def __init__(
        self,
        code: str,
        message: str,
        http_status: int,
        correlation_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.correlation_id = correlation_id or ""

    def to_response(self) -> JsonResponse:
        return no_store_json_response(
            {
                "code": self.code,
                "message": self.message,
                "retryable": False,
                "degraded_fallback_used": False,
                "correlation_id": self.correlation_id,
            },
            status=self.http_status,
        )


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified server-side principal derived solely from trusted credentials."""

    tenant_id: str
    actor_id: str
    roles: tuple[str, ...]
    auth_method: str
    workspace_slug: Optional[str] = None

    @property
    def primary_role(self) -> str:
        if not self.roles:
            return ""
        return max(self.roles, key=lambda r: ROLE_RANK.get(r, 0))


def no_store_json_response(payload: dict[str, Any], status: int = 200) -> JsonResponse:
    """Return JSON response with mandatory Cache-Control: no-store header."""
    resp = JsonResponse(payload, status=status)
    resp["Cache-Control"] = "no-store"
    resp["Pragma"] = "no-cache"
    return resp


def get_validated_signing_secret(
    explicit_secret: Optional[str] = None,
) -> bytes:
    """Resolve signing secret from explicit injection, env, or Django settings.

    Never falls back to a hardcoded default secret.
    """
    raw = (
        explicit_secret
        or os.environ.get("PLANE_R40_SIGNING_SECRET")
        or getattr(settings, "SECRET_KEY", "")
    )
    if not raw or len(raw.strip()) < 16:
        raise AuthError(
            code="AUTH_SECRET_MISCONFIGURED",
            message="Server signing secret is missing or too short.",
            http_status=500,
        )
    return raw.encode("utf-8")


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    raw = base64.b64decode((data + pad).encode("ascii"), altchars=b"-_", validate=True)
    if not data or _b64url_encode(raw) != data:
        raise ValueError("Noncanonical base64url")
    return raw


def issue_signed_bearer_token(
    *,
    tenant_id: str,
    actor_id: str,
    roles: Sequence[str],
    ttl_seconds: int = 3600,
    signing_secret: Optional[str] = None,
    workspace_slug: Optional[str] = None,
) -> str:
    """Mint an HMAC-SHA256 signed Bearer token for verified principals."""
    secret = get_validated_signing_secret(signing_secret)
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": actor_id,
        "tid": tenant_id,
        "roles": list(roles),
        "iat": now,
        "exp": now + int(ttl_seconds),
    }
    if workspace_slug:
        payload["wslug"] = workspace_slug
    h_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    p_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret, signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def verify_signed_bearer_token(
    token: str,
    *,
    signing_secret: Optional[str] = None,
) -> AuthenticatedPrincipal:
    """Verify HMAC-SHA256 signed Bearer token with constant-time comparison."""
    secret = get_validated_signing_secret(signing_secret)
    try:
        if len(token) > 8192:
            raise ValueError("Token too large")
        h_b64, p_b64, s_b64 = token.split(".")
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(secret, signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected_sig, _b64url_decode(s_b64)):
            raise ValueError("Invalid signature")
        header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if header != {"alg": "HS256", "typ": "JWT"} or not isinstance(payload, dict):
            raise ValueError("Invalid token structure")
        tenant_id = payload["tid"]
        actor_id = payload["sub"]
        raw_roles = payload["roles"]
        exp = payload["exp"]
        if not all(
            isinstance(v, str) and v and v == v.strip() for v in (tenant_id, actor_id)
        ):
            raise ValueError("Invalid subject")
        if not isinstance(raw_roles, list) or not all(
            isinstance(r, str) for r in raw_roles
        ):
            raise ValueError("Invalid roles")
        if "wslug" in payload and not isinstance(payload["wslug"], str):
            raise ValueError("Invalid workspace")
        if type(exp) is not int:
            raise ValueError("Invalid expiry")
    except (ValueError, KeyError, binascii.Error, RecursionError) as exc:
        raise AuthError("UNAUTHENTICATED", "Invalid Bearer token.", 401) from exc
    if int(time.time()) >= exp:
        raise AuthError("UNAUTHENTICATED", "Bearer token has expired.", 401)
    roles = tuple(r.strip().lower() for r in raw_roles if r.strip())
    return AuthenticatedPrincipal(
        tenant_id=tenant_id,
        actor_id=actor_id,
        roles=roles,
        auth_method="bearer_hmac",
        workspace_slug=payload.get("wslug"),
    )


def _membership_principal(workspace, user_id, numeric_role, method):
    role = PLANE_NUMERIC_ROLE_MAP.get(numeric_role)
    roles = (role,) if role else ()
    if role == "admin" and workspace.owner_id == user_id:
        roles = ("owner", "admin")
    return AuthenticatedPrincipal(
        tenant_id=str(workspace.id),
        actor_id=str(user_id),
        roles=roles,
        auth_method=method,
        workspace_slug=workspace.slug,
    )


def _active_membership(user_id, method, tenant_id=None, slug=None):
    """Select by the route's resource, never a role ranking or identity header."""
    from plane.db.models import WorkspaceMember

    rows = WorkspaceMember.objects.select_related("workspace").filter(
        member_id=user_id, member__is_active=True, is_active=True
    )
    if tenant_id is not None:
        try:
            tenant = uuid.UUID(str(tenant_id))
        except ValueError as exc:
            raise AuthError("TENANT_MISMATCH", "Invalid workspace.", 403) from exc
        rows = rows.filter(workspace_id=tenant)
    if slug is not None:
        rows = rows.filter(workspace__slug=slug)
    matches = list(rows.order_by()[:2])
    if len(matches) > 1:
        raise AuthError("TENANT_MISMATCH", "An explicit workspace is required.", 403)
    if not matches:
        if method != "bearer_hmac" and (tenant_id is not None or slug is not None):
            raise AuthError("TENANT_MISMATCH", "Workspace access denied.", 403)
        return None
    return _membership_principal(matches[0].workspace, user_id, matches[0].role, method)


def _lookup_django_api_key(raw_key, tenant_id=None, slug=None):
    from django.db.models import Q
    from django.utils import timezone

    from plane.db.models import APIToken, WorkspaceMember

    api_token = (
        APIToken.objects.select_related("user", "workspace")
        .filter(
            Q(expired_at__gt=timezone.now()) | Q(expired_at__isnull=True),
            Q(user__is_active=True),
            token=raw_key,
            is_active=True,
        )
        .first()
    )
    if not api_token:
        return None
    workspace = api_token.workspace
    user = api_token.user
    if workspace is None:
        return _active_membership(user.pk, "api_key", tenant_id, slug)
    membership = WorkspaceMember.objects.filter(
        workspace=workspace,
        member=user,
        is_active=True,
    ).first()
    if not membership:
        return None
    return _membership_principal(workspace, user.id, membership.role, "api_key")


def _lookup_django_session_user(request, tenant_id=None, slug=None):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or not user.is_active:
        return None
    return _active_membership(user.pk, "session", tenant_id, slug)


def _lookup_django_bearer(claims):
    """Bound a signed grant by today's workspace membership and role."""
    try:
        actor = uuid.UUID(claims.actor_id)
    except ValueError:
        return None
    live = _active_membership(
        actor, "bearer_hmac", claims.tenant_id, claims.workspace_slug
    )
    if live is None:
        return None
    return AuthenticatedPrincipal(
        tenant_id=live.tenant_id,
        actor_id=live.actor_id,
        roles=tuple(role for role in live.roles if role in claims.roles),
        auth_method=live.auth_method,
        workspace_slug=live.workspace_slug,
    )


class DjangoAuthResolver:
    """Resolve one credential and verify it against the resource selected by the server."""

    def __init__(
        self,
        *,
        api_key_lookup: Optional[
            Callable[[str], Optional[AuthenticatedPrincipal]]
        ] = None,
        session_lookup: Optional[
            Callable[[Any], Optional[AuthenticatedPrincipal]]
        ] = None,
        bearer_lookup: Callable[
            [AuthenticatedPrincipal], Optional[AuthenticatedPrincipal]
        ] = _lookup_django_bearer,
        signing_secret: Optional[str] = None,
    ) -> None:
        self._api_key_lookup = api_key_lookup
        self._session_lookup = session_lookup
        self._bearer_lookup = bearer_lookup
        self._signing_secret = signing_secret

    def resolve(
        self, request: Any, *, tenant_id=None, slug=None
    ) -> AuthenticatedPrincipal:
        headers = getattr(request, "headers", {}) or {}
        api_key = headers.get("X-Api-Key", headers.get("x-api-key"))
        auth_header = headers.get("Authorization", headers.get("authorization"))
        if api_key is not None and auth_header is not None:
            raise AuthError("UNAUTHENTICATED", "Provide one credential.", 401)
        if api_key is not None:
            if not api_key.strip():
                raise AuthError("UNAUTHENTICATED", "An API key is required.", 401)
            principal = (
                self._api_key_lookup(api_key)
                if self._api_key_lookup
                else _lookup_django_api_key(api_key, tenant_id, slug)
            )
        elif auth_header is not None:
            scheme, _, token = auth_header.strip().partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise AuthError("UNAUTHENTICATED", "Expected a Bearer credential.", 401)
            principal = self._bearer_lookup(
                verify_signed_bearer_token(
                    token.strip(), signing_secret=self._signing_secret
                )
            )
        else:
            principal = (
                self._session_lookup(request)
                if self._session_lookup
                else _lookup_django_session_user(request, tenant_id, slug)
            )
        if principal is None:
            raise AuthError("UNAUTHENTICATED", "Active credentials are required.", 401)
        if (slug is not None and principal.workspace_slug != slug) or (
            tenant_id is not None and principal.tenant_id != str(tenant_id)
        ):
            raise AuthError("TENANT_MISMATCH", "Workspace access denied.", 403)

        # Reject conflicting tenant header even for authenticated callers
        claimed_tenant = (
            headers.get("X-Tenant-Id") or headers.get("x-tenant-id") or ""
        ).strip()
        if claimed_tenant and claimed_tenant != principal.tenant_id:
            raise AuthError(
                code="TENANT_HEADER_MISMATCH",
                message="Requested tenant header does not match authenticated scope.",
                http_status=403,
            )

        return principal


def enforce_auth_guard(
    request: Any,
    *,
    required_roles: Sequence[str] = ("owner", "admin", "member"),
    resource_tenant_id: Optional[str] = None,
    resource_workspace_slug: Optional[str] = None,
    resolver: Optional[DjangoAuthResolver] = None,
) -> AuthenticatedPrincipal:
    """Authenticate request, enforce tenant isolation, and enforce RBAC roles."""
    active_resolver = resolver or DjangoAuthResolver()
    principal = active_resolver.resolve(
        request, tenant_id=resource_tenant_id, slug=resource_workspace_slug
    )

    allowed = {r.strip().lower() for r in required_roles if r.strip()}
    if not principal.roles or not any(r in allowed for r in principal.roles):
        raise AuthError(
            code="FORBIDDEN_ROLE",
            message="Authenticated principal lacks required role.",
            http_status=403,
        )

    return principal
