"""Positive and negative regression tests for plane.core_auth.guard."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# Bootstrap Django settings cleanly for standalone L1 execution
APISERVER_DIR = Path(__file__).resolve().parents[2]
if str(APISERVER_DIR) not in sys.path:
    sys.path.insert(0, str(APISERVER_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "plane.settings.test")
os.environ.setdefault(
    "SECRET_KEY", "test-only-plane-core-auth-secret-32-chars"
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

import django  # noqa: E402
from django.conf import settings  # noqa: E402

if not settings.configured:
    django.setup()
else:
    try:
        django.setup()
    except RuntimeError:
        pass

from plane.core_auth.guard import (  # noqa: E402
    AuthError,
    AuthenticatedPrincipal,
    DjangoAuthResolver,
    enforce_auth_guard,
    issue_signed_bearer_token,
    verify_signed_bearer_token,
)

TEST_SECRET = "unit-test-hmac-sha256-signing-secret-2026"


def _fake_request(headers=None, user=None):
    return SimpleNamespace(headers=headers or {}, user=user)


def test_bearer_token_roundtrip_and_rbac_pass():
    token = issue_signed_bearer_token(
        tenant_id="tenant-alpha",
        actor_id="user-1",
        roles=["member"],
        signing_secret=TEST_SECRET,
    )
    resolver = DjangoAuthResolver(signing_secret=TEST_SECRET)
    req = _fake_request(headers={"Authorization": f"Bearer {token}"})
    principal = enforce_auth_guard(
        req,
        required_roles=("owner", "admin", "member"),
        resource_tenant_id="tenant-alpha",
        resolver=resolver,
    )
    assert principal.tenant_id == "tenant-alpha"
    assert principal.actor_id == "user-1"
    assert principal.primary_role == "member"
    assert principal.auth_method == "bearer_hmac"


def test_missing_credentials_and_spoofed_headers_fail_closed_401():
    resolver = DjangoAuthResolver(
        api_key_lookup=lambda _k: None,
        session_lookup=lambda _r: None,
        signing_secret=TEST_SECRET,
    )
    spoofed = _fake_request(
        headers={
            "x-tenant-id": "tenant-victim",
            "x-actor-id": "admin-spoof",
            "x-actor-roles": "owner,admin",
            "x-actor-permissions": "*",
        }
    )
    with pytest.raises(AuthError) as exc_info:
        enforce_auth_guard(spoofed, resolver=resolver)
    assert exc_info.value.http_status == 401
    assert exc_info.value.code == "UNAUTHENTICATED"
    resp = exc_info.value.to_response()
    assert resp.status_code == 401
    assert resp["Cache-Control"] == "no-store"
    assert json.loads(resp.content)["code"] == "UNAUTHENTICATED"


def test_tampered_bearer_token_fails_401():
    token = issue_signed_bearer_token(
        tenant_id="tenant-alpha",
        actor_id="user-1",
        roles=["owner"],
        signing_secret=TEST_SECRET,
    )
    tampered = token[:-4] + "AAAA"
    with pytest.raises(AuthError) as exc_info:
        verify_signed_bearer_token(tampered, signing_secret=TEST_SECRET)
    assert exc_info.value.http_status == 401


def test_expired_bearer_token_fails_401():
    token = issue_signed_bearer_token(
        tenant_id="tenant-alpha",
        actor_id="user-1",
        roles=["owner"],
        ttl_seconds=-5,
        signing_secret=TEST_SECRET,
    )
    with pytest.raises(AuthError) as exc_info:
        verify_signed_bearer_token(token, signing_secret=TEST_SECRET)
    assert exc_info.value.http_status == 401


def test_tenant_header_mismatch_fails_403():
    token = issue_signed_bearer_token(
        tenant_id="tenant-alpha",
        actor_id="user-1",
        roles=["admin"],
        signing_secret=TEST_SECRET,
    )
    resolver = DjangoAuthResolver(signing_secret=TEST_SECRET)
    req = _fake_request(
        headers={
            "Authorization": f"Bearer {token}",
            "X-Tenant-Id": "tenant-beta",
        }
    )
    with pytest.raises(AuthError) as exc_info:
        enforce_auth_guard(req, resolver=resolver)
    assert exc_info.value.http_status == 403
    assert exc_info.value.code == "TENANT_HEADER_MISMATCH"


def test_cross_tenant_resource_access_fails_403():
    token = issue_signed_bearer_token(
        tenant_id="tenant-alpha",
        actor_id="user-1",
        roles=["owner"],
        signing_secret=TEST_SECRET,
    )
    resolver = DjangoAuthResolver(signing_secret=TEST_SECRET)
    req = _fake_request(headers={"Authorization": f"Bearer {token}"})
    with pytest.raises(AuthError) as exc_info:
        enforce_auth_guard(
            req,
            resource_tenant_id="tenant-beta",
            resolver=resolver,
        )
    assert exc_info.value.http_status == 403
    assert exc_info.value.code == "TENANT_MISMATCH"


def test_empty_roles_or_insufficient_role_fails_403():
    resolver = DjangoAuthResolver(signing_secret=TEST_SECRET)
    for roles in ([], ["guest"], ["viewer"]):
        token = issue_signed_bearer_token(
            tenant_id="tenant-alpha",
            actor_id="user-1",
            roles=roles,
            signing_secret=TEST_SECRET,
        )
        req = _fake_request(headers={"Authorization": f"Bearer {token}"})
        with pytest.raises(AuthError) as exc_info:
            enforce_auth_guard(
                req,
                required_roles=("owner", "admin", "member"),
                resolver=resolver,
            )
        assert exc_info.value.http_status == 403
        assert exc_info.value.code == "FORBIDDEN_ROLE"


def test_api_key_lookup_and_session_lookup_resolution():
    expected = AuthenticatedPrincipal(
        tenant_id="tenant-ws-1",
        actor_id="actor-42",
        roles=("admin",),
        auth_method="api_key",
    )
    resolver = DjangoAuthResolver(
        api_key_lookup=lambda k: (
            expected if k == "plane_live_valid_key" else None
        ),
        session_lookup=lambda _r: None,
        signing_secret=TEST_SECRET,
    )
    ok_req = _fake_request(headers={"X-Api-Key": "plane_live_valid_key"})
    principal = enforce_auth_guard(ok_req, resolver=resolver)
    assert principal == expected

    bad_req = _fake_request(headers={"X-Api-Key": "plane_live_invalid_key"})
    with pytest.raises(AuthError) as exc_info:
        enforce_auth_guard(bad_req, resolver=resolver)
    assert exc_info.value.http_status == 401
