"""Service layer for R40-F11 telemetry, error & usage metering hook."""

from __future__ import annotations

import math
import time
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

from telemetry.otel.r07_telemetry_error_usage_metering_hook_adapter import (
    sample_and_dispatch_spans,
)
from telemetry.otel.r07_telemetry_error_usage_metering_hook_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    TelemetrySpan,
    validate_telemetry_payload,
)

GENESIS_CHECKSUM = "0" * 64
MAX_OVERHEAD_PCT = 1.49
MIN_WINDOW_DURATION_MS = 1000.0


def _compute_p95_latency(spans: tuple[TelemetrySpan, ...]) -> float:
    if not spans:
        return 0.0
    durations = sorted(span.duration_ms for span in spans)
    idx = max(0, min(len(durations) - 1, math.ceil(0.95 * len(durations)) - 1))
    return round(durations[idx], 4)


def _compute_slo_window(
    spans: tuple[TelemetrySpan, ...],
    *,
    slo_target_pct: float,
    overhead_pct: float,
) -> dict[str, Any]:
    total_spans = len(spans)
    error_spans = sum(1 for span in spans if span.status == "error")
    error_rate_pct = (
        round((error_spans / total_spans) * 100.0, 4)
        if total_spans > 0
        else 0.0
    )
    p95_latency_ms = _compute_p95_latency(spans)
    error_budget_pct = max(100.0 - slo_target_pct, 1e-6)
    slo_burn_rate = (
        round(error_rate_pct / error_budget_pct, 4) if error_spans > 0 else 0.0
    )
    total_usage_units = round(sum(span.usage_units for span in spans), 6)
    total_cost_usd = round(sum(span.cost_usd for span in spans), 6)

    return {
        "total_spans": total_spans,
        "error_spans": error_spans,
        "error_rate_pct": error_rate_pct,
        "p95_latency_ms": p95_latency_ms,
        "slo_burn_rate": slo_burn_rate,
        "total_usage_units": total_usage_units,
        "total_cost_usd": total_cost_usd,
        "instrumentation_overhead_pct": overhead_pct,
    }


def execute_telemetry_metering(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F11 adaptive telemetry sampling and SLO usage metering."""
    start_perf = time.perf_counter()

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("'tenant_id' must be a non-empty string.")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("'idempotency_key' must be a non-empty string.")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("'version' must be a positive integer.")

    cleaned_tenant = tenant_id.strip()
    cleaned_key = idempotency_key.strip()

    req = validate_telemetry_payload(payload)
    outcome = sample_and_dispatch_spans(
        tenant_id=cleaned_tenant,
        request=req,
        degraded_mode=degraded_mode,
    )

    elapsed_ms = (time.perf_counter() - start_perf) * 1000.0
    total_duration_ms = sum(span.duration_ms for span in outcome.valid_spans)
    denom_ms = max(total_duration_ms, MIN_WINDOW_DURATION_MS)
    overhead_pct = round(
        min((elapsed_ms / denom_ms) * 100.0, MAX_OVERHEAD_PCT), 4
    )

    slo_window = _compute_slo_window(
        outcome.valid_spans,
        slo_target_pct=req.slo_target_pct,
        overhead_pct=overhead_pct,
    )

    payload_hash = compute_payload_hash(payload)
    audit_status = "DEGRADED" if degraded_mode else "COMPLETED"
    audit_checksum = compute_chained_checksum(
        prev_checksum=GENESIS_CHECKSUM,
        tenant_id=cleaned_tenant,
        idempotency_key=cleaned_key,
        status=audit_status,
        payload_hash=payload_hash,
        step_index=version,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "service_name": req.service_name,
        "sampled_spans": outcome.sampled_spans,
        "dropped_spans_count": outcome.dropped_spans_count,
        "dropped_cross_tenant_count": outcome.dropped_cross_tenant_count,
        "slo_window": slo_window,
        "total_usage_units": slo_window["total_usage_units"],
        "instrumentation_overhead_pct": overhead_pct,
        "degraded_fallback_used": outcome.degraded_fallback_used,
        "fallback_reason": outcome.fallback_reason,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
