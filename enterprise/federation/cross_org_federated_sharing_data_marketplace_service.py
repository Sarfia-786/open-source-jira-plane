"""Capability negotiation and ReBAC handshake service for R40-F37."""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import os
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

_SCHEMA_MODULE_NAME = (
    "_kestrel_r40_f37_cross_org_federated_sharing_data_marketplace_schema"
)
_HMAC_KEY_ENV_VAR = "KESTREL_FEDERATION_HMAC_KEY"


def _load_sibling(module_name: str, filename: str) -> ModuleType:
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load sibling module: {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_schema = _load_sibling(
    _SCHEMA_MODULE_NAME,
    "cross_org_federated_sharing_data_marketplace_schema.py",
)

ALLOWED_REBAC_PREFIXES: tuple[str, ...] = _schema.ALLOWED_REBAC_PREFIXES
EVENT_TYPE: str = _schema.EVENT_TYPE
FEATURE_ID: str = _schema.FEATURE_ID
SCHEMA_VERSION: str = _schema.SCHEMA_VERSION
SLA_NEGOTIATION_MS: float = _schema.SLA_NEGOTIATION_MS
SUPPORTED_CAPABILITIES: frozenset[str] = _schema.SUPPORTED_CAPABILITIES
validate_federation_payload = _schema.validate_federation_payload


def _validate_identifier(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _resolve_hmac_key() -> tuple[bytes, str]:
    configured = os.environ.get(_HMAC_KEY_ENV_VAR, "").strip()
    if configured:
        return configured.encode("utf-8"), "env"
    return secrets.token_bytes(32), "ephemeral"


def negotiate_capabilities(
    requested_capabilities: list[str],
    data_classification: str,
) -> tuple[list[str], list[str]]:
    """Negotiate supported capabilities for the given classification."""
    negotiated: list[str] = []
    unsupported: list[str] = []
    for cap in sorted(requested_capabilities):
        if cap not in SUPPORTED_CAPABILITIES:
            unsupported.append(cap)
            continue
        if data_classification == "restricted" and cap == "stream":
            unsupported.append(cap)
            continue
        negotiated.append(cap)
    return negotiated, unsupported


def verify_rebac_scopes(
    rebac_scopes: list[str],
) -> tuple[list[str], list[str]]:
    """Verify requested ReBAC scopes against allowed namespace prefixes."""
    granted: list[str] = []
    denied: list[str] = []
    for scope in sorted(rebac_scopes):
        if any(scope.startswith(prefix) for prefix in ALLOWED_REBAC_PREFIXES):
            if len(scope.split(":", 1)[1].strip()) > 0:
                granted.append(scope)
                continue
        denied.append(scope)
    return granted, denied


def _compute_handshake_digests(
    canonical_payload: str,
    signing_key: bytes,
) -> tuple[str, str]:
    payload_bytes = canonical_payload.encode("utf-8")
    digest_sha256 = hashlib.sha256(payload_bytes).hexdigest()
    handshake_hmac_sha256 = hmac.new(
        signing_key,
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()
    return digest_sha256, handshake_hmac_sha256


def run_federated_sharing_handshake(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate payload, negotiate capabilities, verify ReBAC, and sign."""
    start_ns = time.perf_counter_ns()
    clean_tenant = _validate_identifier(tenant_id, "tenant_id")
    clean_actor = _validate_identifier(actor_id, "actor_id")
    clean_idem = _validate_identifier(idempotency_key, "idempotency_key")

    normalized = validate_federation_payload(payload)
    partner_org_id: str = normalized["partner_org_id"]
    requested_capabilities: list[str] = normalized["requested_capabilities"]
    data_classification: str = normalized["data_classification"]
    rebac_scopes: list[str] = normalized["rebac_scopes"]
    handshake_ttl_seconds: int = normalized["handshake_ttl_seconds"]
    expected_hmac: str | None = normalized["expected_hmac"]
    override_latency_ms: float | None = normalized["measured_negotiation_ms"]

    negotiated_capabilities, unsupported_capabilities = negotiate_capabilities(
        requested_capabilities=requested_capabilities,
        data_classification=data_classification,
    )
    granted_scopes, denied_scopes = verify_rebac_scopes(rebac_scopes)

    canonical_payload = json.dumps(
        {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "tenant_id": clean_tenant,
            "partner_org_id": partner_org_id,
            "data_classification": data_classification,
            "negotiated_capabilities": negotiated_capabilities,
            "granted_scopes": granted_scopes,
            "handshake_ttl_seconds": handshake_ttl_seconds,
        },
        sort_keys=True,
        separators=(",", ":"),
    )

    signing_key, key_source = _resolve_hmac_key()
    digest_sha256, handshake_hmac_sha256 = _compute_handshake_digests(
        canonical_payload=canonical_payload,
        signing_key=signing_key,
    )

    if expected_hmac is not None:
        hmac_verified = hmac.compare_digest(
            handshake_hmac_sha256,
            expected_hmac,
        )
    else:
        hmac_verified = True

    if (
        negotiated_capabilities
        and granted_scopes
        and not denied_scopes
        and hmac_verified
    ):
        handshake_status = "established"
    elif negotiated_capabilities and granted_scopes and hmac_verified:
        handshake_status = "partial"
    else:
        handshake_status = "rejected"

    computed_latency_ms = round(
        (time.perf_counter_ns() - start_ns) / 1_000_000.0,
        4,
    )
    measured_latency_ms = (
        override_latency_ms
        if override_latency_ms is not None
        else computed_latency_ms
    )
    sla_met = measured_latency_ms < SLA_NEGOTIATION_MS

    event_id_seed = (
        f"{clean_tenant}:{clean_actor}:{clean_idem}:{digest_sha256}"
    )
    event_id_hash = hashlib.sha256(event_id_seed.encode("utf-8")).hexdigest()
    event_id = f"r40-f37-{event_id_hash[:24]}"

    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "type": EVENT_TYPE,
        "source": f"/kestrel/r40/tenants/{clean_tenant}/federation",
        "id": event_id,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "subject": FEATURE_ID,
        "idempotencykey": clean_idem,
        "data": {
            "feature_id": FEATURE_ID,
            "tenant_id": clean_tenant,
            "actor_id": clean_actor,
            "idempotency_key": clean_idem,
            "partner_org_id": partner_org_id,
            "data_classification": data_classification,
            "handshake_status": handshake_status,
            "negotiated_capabilities": negotiated_capabilities,
            "unsupported_capabilities": unsupported_capabilities,
            "granted_scopes": granted_scopes,
            "denied_scopes": denied_scopes,
            "handshake_ttl_seconds": handshake_ttl_seconds,
            "digest_sha256": digest_sha256,
            "hmac_verified": hmac_verified,
            "sla_met": sla_met,
            "measured_latency_ms": measured_latency_ms,
        },
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_idem,
        "partner_org_id": partner_org_id,
        "data_classification": data_classification,
        "handshake_status": handshake_status,
        "requested_capabilities": requested_capabilities,
        "negotiated_capabilities": negotiated_capabilities,
        "unsupported_capabilities": unsupported_capabilities,
        "rebac_scopes": rebac_scopes,
        "granted_scopes": granted_scopes,
        "denied_scopes": denied_scopes,
        "handshake_ttl_seconds": handshake_ttl_seconds,
        "digest_sha256": digest_sha256,
        "handshake_hmac_sha256": handshake_hmac_sha256,
        "hmac_key_source": key_source,
        "hmac_verified": hmac_verified,
        "sla_threshold_ms": SLA_NEGOTIATION_MS,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
        "cloudevent": cloudevent,
    }


__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "SLA_NEGOTIATION_MS",
    "negotiate_capabilities",
    "run_federated_sharing_handshake",
    "validate_federation_payload",
    "verify_rebac_scopes",
]
