"""Centralized fail-closed server-side auth, tenant isolation, and RBAC guard."""

from plane.core_auth.guard import (
    AuthError,
    AuthenticatedPrincipal,
    DjangoAuthResolver,
    ROLE_RANK,
    SPOOFABLE_IDENTITY_HEADERS,
    enforce_auth_guard,
    issue_signed_bearer_token,
    no_store_json_response,
    verify_signed_bearer_token,
)

__all__ = [
    "AuthError",
    "AuthenticatedPrincipal",
    "DjangoAuthResolver",
    "ROLE_RANK",
    "SPOOFABLE_IDENTITY_HEADERS",
    "enforce_auth_guard",
    "issue_signed_bearer_token",
    "no_store_json_response",
    "verify_signed_bearer_token",
]
