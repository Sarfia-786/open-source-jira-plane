"""Domain service for R40-F32 sandboxed plugin marketplace hook runtime."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from .sandboxed_plugin_marketplace_hook_runtime_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_COLD_START_MS,
    validate_plugin_payload,
)

_DEFAULT_TOKEN_ENV = "KESTREL_R40_F32_TOKEN_KEY"
_FALLBACK_TOKEN_KEY = "kestrel-plugin-sandbox-dev-key"


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def _resolve_token_key(token_key: bytes | None) -> bytes:
    if token_key is not None:
        return token_key
    raw = os.environ.get(_DEFAULT_TOKEN_ENV, _FALLBACK_TOKEN_KEY)
    return raw.encode("utf-8")


def enforce_capability_manifest(
    requested: tuple[str, ...], granted: tuple[str, ...]
) -> None:
    """Enforce strict capability-manifest sandboxing for plugin hooks."""
    granted_set = set(granted)
    denied = [cap for cap in requested if cap not in granted_set]
    if denied:
        raise PermissionError(f"Capability denied: {', '.join(denied)}")


def compute_attestation_sha256(attestation: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 sandbox attestation hash."""
    return hashlib.sha256(
        _canonical_json(attestation).encode("utf-8")
    ).hexdigest()


def sign_hook_token(attestation_sha256: str, token_key: bytes) -> str:
    """Create an HMAC-SHA256 hook execution token."""
    return hmac.new(
        token_key, attestation_sha256.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_hook_token(
    attestation_sha256: str, token: str, token_key: bytes
) -> bool:
    """Verify an HMAC-SHA256 hook execution token in constant time."""
    expected = sign_hook_token(attestation_sha256, token_key)
    return hmac.compare_digest(expected, token)


def build_cloudevent(
    tenant_id: str, actor_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Wrap an R40-F32 result payload in a CloudEvents 1.0 envelope."""
    return {
        "datacontenttype": "application/json",
        "data": data,
        "id": str(uuid.uuid4()),
        "source": f"/kestrel/tenants/{tenant_id}/plugins/runtime",
        "specversion": "1.0",
        "subject": f"{FEATURE_ID}:{actor_id}",
        "time": datetime.now(timezone.utc).isoformat(),
        "type": EVENT_TYPE,
    }


class SandboxedPluginRuntimeService:
    """Service enforcing capability sandboxing and signed hook attestation."""

    def __init__(self, token_key: bytes | None = None) -> None:
        self._token_key = _resolve_token_key(token_key)

    def process(
        self, tenant_id: str, actor_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Validate payload, enforce sandbox, attest, and return result."""
        request = validate_plugin_payload(payload)
        enforce_capability_manifest(
            request.requested_capabilities, request.granted_capabilities
        )

        attestation = {
            "granted_capabilities": sorted(set(request.granted_capabilities)),
            "hook_event": request.hook_event,
            "memory_limit_mb": request.memory_limit_mb,
            "plugin_id": request.plugin_id,
            "requested_capabilities": sorted(
                set(request.requested_capabilities)
            ),
            "timeout_ms": request.timeout_ms,
        }
        attestation_sha256 = compute_attestation_sha256(attestation)
        hook_token_hmac = sign_hook_token(attestation_sha256, self._token_key)
        token_verified = verify_hook_token(
            attestation_sha256, hook_token_hmac, self._token_key
        )
        sla_met = request.measured_cold_start_ms < SLA_COLD_START_MS

        event_data = {
            "attestation_sha256": attestation_sha256,
            "feature_id": FEATURE_ID,
            "hook_event": request.hook_event,
            "measured_cold_start_ms": request.measured_cold_start_ms,
            "plugin_id": request.plugin_id,
            "sla_met": sla_met,
        }
        cloudevent = build_cloudevent(tenant_id, actor_id, event_data)

        return {
            "attestation_sha256": attestation_sha256,
            "cloudevent": cloudevent,
            "event_type": EVENT_TYPE,
            "feature_id": FEATURE_ID,
            "granted_capabilities": list(request.granted_capabilities),
            "hook_event": request.hook_event,
            "hook_token_hmac": hook_token_hmac,
            "measured_cold_start_ms": request.measured_cold_start_ms,
            "memory_limit_mb": request.memory_limit_mb,
            "plugin_id": request.plugin_id,
            "sandbox_enforced": True,
            "schema_version": SCHEMA_VERSION,
            "sla_met": sla_met,
            "timeout_ms": request.timeout_ms,
            "token_verified": token_verified,
        }
