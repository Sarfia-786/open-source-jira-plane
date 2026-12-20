"""Centralized fail-closed server-side auth, tenant isolation & RBAC guard.

Enforces:
- Real credential extraction ONLY: API key (SHA-256/DB lookup), signed Bearer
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
import hashlib
import hmac
import json
import os
import time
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


def no_store_json_response(
    payload: dict[str, Any], status: int = 200
) -> JsonResponse:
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
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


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
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode(
            "utf-8"
        )
    )
    p_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
            "utf-8"
        )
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
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Malformed Bearer token.",
            http_status=401,
        )
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(secret, signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(s_b64)
        header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    except Exception as exc:
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Invalid Bearer token encoding.",
            http_status=401,
        ) from exc

    if header.get("alg") != "HS256":
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Unsupported token algorithm.",
            http_status=401,
        )

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Invalid Bearer token signature.",
            http_status=401,
        )

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or int(time.time()) >= int(exp):
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Bearer token has expired.",
            http_status=401,
        )

    tenant_id = str(payload.get("tid") or "").strip()
    actor_id = str(payload.get("sub") or "").strip()
    raw_roles = payload.get("roles")
    roles = tuple(
        str(r).strip().lower()
        for r in (raw_roles if isinstance(raw_roles, list) else [])
        if str(r).strip()
    )
    if not tenant_id or not actor_id:
        raise AuthError(
            code="UNAUTHENTICATED",
            message="Bearer token missing tenant or subject claim.",
            http_status=401,
        )

    return AuthenticatedPrincipal(
        tenant_id=tenant_id,
        actor_id=actor_id,
        roles=roles,
        auth_method="bearer_hmac",
        workspace_slug=payload.get("wslug"),
    )


def _lookup_django_api_key(raw_key: str) -> Optional[AuthenticatedPrincipal]:
    """Resolve an X-Api-Key against Plane's real APIToken + WorkspaceMember tables."""
    from django.db.models import Q
    from django.utils import timezone
    from plane.db.models import APIToken, WorkspaceMember

    token_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    api_token = (
        APIToken.objects.select_related("user", "workspace")
        .filter(
            Q(expired_at__gt=timezone.now()) | Q(expired_at__isnull=True),
            Q(token=raw_key) | Q(token=token_hash),
            is_active=True,
        )
        .first()
    )
    if not api_token:
        return None

    workspace = getattr(api_token, "workspace", None)
    user = api_token.user
    if workspace is not None:
        membership = WorkspaceMember.objects.filter(
            workspace=workspace,
            member=user,
            is_active=True,
        ).first()
        if not membership:
            return None
        role_name = PLANE_NUMERIC_ROLE_MAP.get(membership.role, "")
        return AuthenticatedPrincipal(
            tenant_id=str(workspace.id),
            actor_id=str(user.id),
            roles=(role_name,) if role_name else (),
            auth_method="api_key",
            workspace_slug=workspace.slug,
        )

    membership = (
        WorkspaceMember.objects.select_related("workspace")
        .filter(member=user, is_active=True)
        .order_by("-role", "created_at")
        .first()
    )
    if not membership:
        return None
    role_name = PLANE_NUMERIC_ROLE_MAP.get(membership.role, "")
    return AuthenticatedPrincipal(
        tenant_id=str(membership.workspace.id),
        actor_id=str(user.id),
        roles=(role_name,) if role_name else (),
        auth_method="api_key",
        workspace_slug=membership.workspace.slug,
    )


def _lookup_django_session_user(
    request: Any,
) -> Optional[AuthenticatedPrincipal]:
    """Resolve authenticated Django session user via WorkspaceMember table."""
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return None

    from plane.db.models import WorkspaceMember

    membership = (
        WorkspaceMember.objects.select_related("workspace")
        .filter(member=user, is_active=True)
        .order_by("-role", "created_at")
        .first()
    )
    if not membership:
        return None
    role_name = PLANE_NUMERIC_ROLE_MAP.get(membership.role, "")
    return AuthenticatedPrincipal(
        tenant_id=str(membership.workspace.id),
        actor_id=str(user.id),
        roles=(role_name,) if role_name else (),
        auth_method="session",
        workspace_slug=membership.workspace.slug,
    )


class DjangoAuthResolver:
    """Dependency-injected server-side authentication & RBAC composition root."""

    def __init__(
        self,
        *,
        api_key_lookup: Optional[
            Callable[[str], Optional[AuthenticatedPrincipal]]
        ] = None,
        session_lookup: Optional[
            Callable[[Any], Optional[AuthenticatedPrincipal]]
        ] = None,
        signing_secret: Optional[str] = None,
    ) -> None:
        self._api_key_lookup = api_key_lookup or _lookup_django_api_key
        self._session_lookup = session_lookup or _lookup_django_session_user
        self._signing_secret = signing_secret

    def resolve(self, request: Any) -> AuthenticatedPrincipal:
        headers = getattr(request, "headers", {}) or {}
        api_key = (
            headers.get("X-Api-Key") or headers.get("x-api-key") or ""
        ).strip()
        auth_header = (
            headers.get("Authorization") or headers.get("authorization") or ""
        ).strip()

        principal: Optional[AuthenticatedPrincipal] = None
        if api_key:
            principal = self._api_key_lookup(api_key)
            if principal is None:
                raise AuthError(
                    code="UNAUTHENTICATED",
                    message="Invalid or inactive API key.",
                    http_status=401,
                )
        elif auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            principal = verify_signed_bearer_token(
                token,
                signing_secret=self._signing_secret,
            )
        else:
            principal = self._session_lookup(request)

        if principal is None:
            raise AuthError(
                code="UNAUTHENTICATED",
                message="Authentication credentials were not provided.",
                http_status=401,
            )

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
    resolver: Optional[DjangoAuthResolver] = None,
) -> AuthenticatedPrincipal:
    """Authenticate request, enforce tenant isolation, and enforce RBAC roles."""
    active_resolver = resolver or DjangoAuthResolver()
    principal = active_resolver.resolve(request)

    if (
        resource_tenant_id is not None
        and resource_tenant_id != principal.tenant_id
    ):
        raise AuthError(
            code="TENANT_MISMATCH",
            message="Cross-tenant resource access is forbidden.",
            http_status=403,
        )

    allowed = {r.strip().lower() for r in required_roles if r.strip()}
    if not principal.roles or not any(r in allowed for r in principal.roles):
        raise AuthError(
            code="FORBIDDEN_ROLE",
            message="Authenticated principal lacks required role.",
            http_status=403,
        )

    return principal
