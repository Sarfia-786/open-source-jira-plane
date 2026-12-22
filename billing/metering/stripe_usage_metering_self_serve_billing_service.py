"""Service entrypoint for R40-F20 Stripe usage metering and billing."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from billing.metering.stripe_usage_metering_self_serve_billing_adapter import (
    aggregate_usage_events,
    canonical_json,
    compute_invoice_totals,
    compute_payload_hash,
    evaluate_entitlements,
    verify_stripe_signature,
)
from billing.metering.stripe_usage_metering_self_serve_billing_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_billing_payload,
)

FALLBACK_REASON_DEGRADED = "ses2_cached_grace_entitlements"
ENTITLEMENT_SLA_MS = 10.0


def execute_billing_metering(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F20 metering, entitlement checks, and invoice totals."""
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

    validated = validate_billing_payload(payload)

    signing_payload = {
        k: v for k, v in payload.items() if k != "stripe_signature"
    }
    canonical_body = canonical_json(signing_payload)
    payload_hash = compute_payload_hash(signing_payload)
    webhook_verified = verify_stripe_signature(
        canonical_body, validated.stripe_signature
    )

    aggregated_usage, usage_subtotal_by_metric = aggregate_usage_events(
        validated.usage_events
    )

    check_start = time.perf_counter()
    entitlements = evaluate_entitlements(
        aggregated_usage,
        validated.plan_tier,
        degraded_mode=degraded_mode,
    )
    entitlement_check_ms = round(
        (time.perf_counter() - check_start) * 1000.0, 4
    )
    sla_under_10ms = entitlement_check_ms < ENTITLEMENT_SLA_MS

    subtotal_cents, overage_cents, total_cents = compute_invoice_totals(
        validated.plan_tier,
        usage_subtotal_by_metric,
        entitlements,
    )

    status = "DEGRADED_FALLBACK" if degraded_mode else "COMPLETED"
    fallback_reason = FALLBACK_REASON_DEGRADED if degraded_mode else None

    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status=status,
        payload_hash=payload_hash,
        step_index=version,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "plan_tier": validated.plan_tier,
        "billing_period": validated.billing_period,
        "aggregated_usage": aggregated_usage,
        "entitlements": entitlements,
        "subtotal_cents": subtotal_cents,
        "overage_cents": overage_cents,
        "total_cents": total_cents,
        "webhook_verified": webhook_verified,
        "entitlement_check_ms": entitlement_check_ms,
        "sla_under_10ms": sla_under_10ms,
        "degraded_fallback_used": degraded_mode,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": len(validated.usage_events),
    }
