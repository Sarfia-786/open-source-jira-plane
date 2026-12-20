"""Service entrypoint for R40-F25 controlled rollout feature flags."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from flags.growthbook.r16_feature_flags_controlled_rollout_sdk_adapter import (
    compute_bucket_bps,
    compute_payload_hash,
    evaluate_flag_decision,
)
from flags.growthbook.r16_feature_flags_controlled_rollout_sdk_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_feature_flag_payload,
)


def execute_feature_flags(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Evaluate a feature flag with SHA-256 bucketing and audit checksum."""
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
    if not isinstance(degraded_mode, bool):
        raise ValueError("degraded_mode must be a boolean")

    validated = validate_feature_flag_payload(payload)
    flag_key = validated["flag_key"]
    subject_id = validated["subject_id"]
    rollout_pct = validated["rollout_pct"]

    start_ns = time.perf_counter_ns()
    bucket_bps = compute_bucket_bps(
        tenant_id=tenant_id,
        flag_key=flag_key,
        subject_id=subject_id,
    )
    decision = evaluate_flag_decision(
        bucket_bps=bucket_bps,
        rollout_pct=rollout_pct,
        subject_id=subject_id,
        kill_switch=validated["kill_switch"],
        allowlist_subjects=validated["allowlist_subjects"],
        degraded_mode=degraded_mode,
    )
    eval_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000.0, 6)
    sla_under_2ms = eval_ms < 2.0

    payload_hash = compute_payload_hash(validated)
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
        payload_hash=payload_hash,
        step_index=version,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "flag_key": flag_key,
        "subject_id": subject_id,
        "bucket_bps": bucket_bps,
        "rollout_pct": rollout_pct,
        "enabled": decision["enabled"],
        "variant": decision["variant"],
        "reason": decision["reason"],
        "eval_ms": eval_ms,
        "sla_under_2ms": sla_under_2ms,
        "degraded_fallback_used": decision["degraded_fallback_used"],
        "fallback_reason": decision["fallback_reason"],
        "audit_checksum": audit_checksum,
        "cost_units": 1,
    }
