"""Service entrypoint for R40-F22 CRDT multiplayer co-editing presence."""

from __future__ import annotations

from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from collab.crdt.r11_crdt_multiplayer_co_editing_presence_adapter import (
    canonical_sha256,
    merge_crdt_state_and_presence,
)
from collab.crdt.r11_crdt_multiplayer_co_editing_presence_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_crdt_presence_request,
)


def execute_crdt_presence(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F22 CRDT state merge and presence snapshot."""
    if not isinstance(degraded_mode, bool):
        raise ValueError("degraded_mode must be a bool")

    normalized = validate_crdt_presence_request(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
    )

    if degraded_mode:
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_local_crdt_snapshot"
    else:
        degraded_fallback_used = False
        fallback_reason = None

    merged = merge_crdt_state_and_presence(
        tenant_id=normalized["tenant_id"],
        document_id=normalized["document_id"],
        base_state_vector=normalized["base_state_vector"],
        edits=normalized["edits"],
        presence=normalized["presence"],
        degraded_mode=degraded_mode,
    )

    payload_hash = canonical_sha256(
        {
            "document_id": normalized["document_id"],
            "merged_state_vector": merged["merged_state_vector"],
            "applied_edits_count": merged["applied_edits_count"],
            "cross_tenant_dropped": merged["cross_tenant_dropped"],
            "snapshot_sha256": merged["snapshot_sha256"],
            "degraded_mode": degraded_mode,
        }
    )

    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=normalized["tenant_id"],
        idempotency_key=normalized["idempotency_key"],
        status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
        payload_hash=payload_hash,
        step_index=normalized["version"],
    )

    cost_units = max(1, merged["applied_edits_count"])

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": normalized["tenant_id"],
        "document_id": normalized["document_id"],
        "merged_state_vector": merged["merged_state_vector"],
        "applied_edits_count": merged["applied_edits_count"],
        "active_editors": merged["active_editors"],
        "cross_tenant_dropped": merged["cross_tenant_dropped"],
        "snapshot_sha256": merged["snapshot_sha256"],
        "propagation_ms": merged["propagation_ms"],
        "sla_under_40ms": merged["sla_under_40ms"],
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
