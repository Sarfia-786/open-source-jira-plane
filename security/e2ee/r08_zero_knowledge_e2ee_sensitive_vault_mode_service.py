"""Domain service for R40-F18 zero-knowledge E2EE vault mode."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from .r08_zero_knowledge_e2ee_sensitive_vault_mode_adapter import (
    evaluate_rebac,
    seal_envelope,
    verify_envelope,
)
from .r08_zero_knowledge_e2ee_sensitive_vault_mode_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    MUTATING_RELATIONS,
    SCHEMA_VERSION,
    validate_vault_payload,
)


def execute_e2ee_vault(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute tenant-isolated ReBAC check and AES-256-GCM vault sealing."""
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be an integer >= 1")

    validated = validate_vault_payload(payload)
    rebac = evaluate_rebac(
        tenant_id=tenant_id,
        vault_id=validated.vault_id,
        actor_id=validated.actor_id,
        required_relation=validated.required_relation,
        relationships=validated.relationships,
    )

    if validated.ciphertext_b64 is not None:
        envelope = verify_envelope(
            tenant_id=tenant_id,
            vault_id=validated.vault_id,
            key_epoch=validated.key_epoch,
            ciphertext_b64=validated.ciphertext_b64,
        )
    else:
        preview_bytes = (
            validated.plaintext_preview.encode("utf-8")
            if validated.plaintext_preview is not None
            else b""
        )
        envelope = seal_envelope(
            tenant_id=tenant_id,
            vault_id=validated.vault_id,
            key_epoch=validated.key_epoch,
            plaintext=preview_bytes,
        )

    allowed = bool(rebac["allowed"])
    degraded_fallback_used = False
    fallback_reason: str | None = None
    if degraded_mode:
        degraded_fallback_used = True
        fallback_reason = "ses2_fail_closed_vault_guard"
        if validated.required_relation in MUTATING_RELATIONS:
            allowed = False

    audit_material = {
        "feature_id": FEATURE_ID,
        "tenant_id": tenant_id,
        "vault_id": validated.vault_id,
        "actor_id": validated.actor_id,
        "required_relation": validated.required_relation,
        "allowed": allowed,
        "key_epoch": validated.key_epoch,
        "ciphertext_sha256": envelope["ciphertext_sha256"],
        "aad_sha256": envelope["aad_sha256"],
        "cross_tenant_tuples_dropped": rebac["cross_tenant_tuples_dropped"],
    }
    payload_hash = hashlib.sha256(
        json.dumps(audit_material, sort_keys=True).encode("utf-8")
    ).hexdigest()

    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
        payload_hash=payload_hash,
        step_index=version,
    )

    cost_units = 2 if degraded_mode else 3 + len(validated.relationships)

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "vault_id": validated.vault_id,
        "actor_id": validated.actor_id,
        "required_relation": validated.required_relation,
        "allowed": allowed,
        "granted_relations": rebac["granted_relations"],
        "cross_tenant_tuples_dropped": rebac["cross_tenant_tuples_dropped"],
        "key_epoch": validated.key_epoch,
        "envelope": envelope,
        "zero_knowledge_verified": bool(envelope["zero_knowledge_verified"]),
        "rebac_decision_ms": rebac["rebac_decision_ms"],
        "sla_under_6ms": rebac["sla_under_6ms"],
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
