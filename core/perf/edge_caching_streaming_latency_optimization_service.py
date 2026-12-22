"""Service entrypoint for R40-F21 edge caching and latency optimization."""

from __future__ import annotations

from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from core.perf.edge_caching_streaming_latency_optimization_adapter import (
    canonical_sha256,
    coalesce_singleflight_requests,
    compute_latency_metrics,
)
from core.perf.edge_caching_streaming_latency_optimization_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_edge_perf_request,
)


def execute_edge_perf(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F21 edge cache singleflight plan and latency check."""
    if not isinstance(degraded_mode, bool):
        raise ValueError("degraded_mode must be a bool")

    normalized = validate_edge_perf_request(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
    )

    if degraded_mode:
        cache_mode = "origin_bypass"
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_edge_cache_bypass"
    else:
        cache_mode = "edge_singleflight"
        degraded_fallback_used = False
        fallback_reason = None

    plan = coalesce_singleflight_requests(
        tenant_id=normalized["tenant_id"],
        route_pattern=normalized["route_pattern"],
        cache_ttl_seconds=normalized["cache_ttl_seconds"],
        cache_mode=cache_mode,
        requests=normalized["requests"],
    )
    latency = compute_latency_metrics(
        baseline_p95_ms=normalized["baseline_p95_ms"],
        optimized_p95_ms=normalized["optimized_p95_ms"],
    )

    payload_hash = canonical_sha256(
        {
            "route_pattern": normalized["route_pattern"],
            "baseline_p95_ms": normalized["baseline_p95_ms"],
            "optimized_p95_ms": normalized["optimized_p95_ms"],
            "cache_ttl_seconds": normalized["cache_ttl_seconds"],
            "cache_mode": cache_mode,
            "cache_plan_digest": plan["cache_plan_digest"],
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

    cost_units = (
        max(1, len(normalized["requests"]))
        if degraded_mode
        else max(1, len(plan["unique_keys"]))
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": normalized["tenant_id"],
        "route_pattern": normalized["route_pattern"],
        "baseline_p95_ms": normalized["baseline_p95_ms"],
        "optimized_p95_ms": normalized["optimized_p95_ms"],
        "p95_reduction_pct": latency["p95_reduction_pct"],
        "sla_40pct_reduction_met": latency["sla_40pct_reduction_met"],
        "cache_ttl_seconds": normalized["cache_ttl_seconds"],
        "cache_mode": cache_mode,
        "unique_keys": plan["unique_keys"],
        "coalesced_count": plan["coalesced_count"],
        "dedup_ratio": plan["dedup_ratio"],
        "cache_plan_digest": plan["cache_plan_digest"],
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
