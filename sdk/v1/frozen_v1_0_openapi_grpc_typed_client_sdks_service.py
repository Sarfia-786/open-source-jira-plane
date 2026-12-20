"""Service entry point for R40-F16 frozen v1.0 OpenAPI/gRPC client SDKs."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from sdk.v1.frozen_v1_0_openapi_grpc_typed_client_sdks_adapter import (
    build_api_key_grant,
    build_sdk_manifests,
    canonical_contract_digest,
    detect_breaking_changes,
)
from sdk.v1.frozen_v1_0_openapi_grpc_typed_client_sdks_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_frozen_sdk_payload,
)

_SLA_LIMIT_MS = 15.0


def execute_frozen_sdk_v1(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Freeze v1.0 OpenAPI/gRPC contract, build SDK metadata, and issue grant.

    Enforces strict input validation, SHA-256 contract digesting, breaking-
    change detection, HMAC-SHA256 key grant attestation, and <15ms SLA check.
    """
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")

    started = time.perf_counter()
    req = validate_frozen_sdk_payload(payload)

    contract_sha256 = canonical_contract_digest(
        contract_version=req.contract_version,
        endpoints=req.endpoints,
    )
    breaking_changes = detect_breaking_changes(
        previous_endpoints=req.previous_endpoints,
        current_endpoints=req.endpoints,
    )
    frozen_compatible = len(breaking_changes) == 0

    if degraded_mode:
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_cached_frozen_contract"
    else:
        degraded_fallback_used = False
        fallback_reason = None

    sdk_manifests = build_sdk_manifests(
        contract_version=req.contract_version,
        contract_sha256=contract_sha256,
        target_sdks=req.target_sdks,
        endpoint_count=len(req.endpoints),
        degraded_mode=degraded_mode,
    )

    api_key_grant = build_api_key_grant(
        tenant_id=tenant_id.strip(),
        idempotency_key=idempotency_key.strip(),
        key_label=req.key_label,
        grant_scopes=req.grant_scopes,
        contract_sha256=contract_sha256,
    )

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    gateway_latency_ms = round(elapsed_ms, 4)
    sla_under_15ms = gateway_latency_ms < _SLA_LIMIT_MS

    canonical_payload = json.dumps(
        {
            "contract_sha256": contract_sha256,
            "contract_version": req.contract_version,
            "degraded_mode": degraded_mode,
            "endpoints": [ep.to_canonical_dict() for ep in req.endpoints],
            "target_sdks": list(req.target_sdks),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    payload_hash = hashlib.sha256(canonical_payload).hexdigest()

    status = "DEGRADED_FALLBACK" if degraded_mode else "COMPLETED"
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status=status,
        payload_hash=payload_hash,
        step_index=version,
    )

    cost_units = 1 if degraded_mode else 1 + len(req.target_sdks)

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "contract_version": req.contract_version,
        "contract_sha256": contract_sha256,
        "breaking_changes": breaking_changes,
        "frozen_compatible": frozen_compatible,
        "sdk_manifests": sdk_manifests,
        "api_key_grant": api_key_grant,
        "gateway_latency_ms": gateway_latency_ms,
        "sla_under_15ms": sla_under_15ms,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
