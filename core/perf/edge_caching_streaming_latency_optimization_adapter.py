"""Domain adapter for R40-F21 singleflight coalescing and latency metrics."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_sha256(data: Any) -> str:
    """Return a deterministic SHA-256 hex digest for JSON-serializable data."""
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def coalesce_singleflight_requests(
    *,
    tenant_id: str,
    route_pattern: str,
    cache_ttl_seconds: int,
    cache_mode: str,
    requests: list[dict[str, str]],
) -> dict[str, Any]:
    """Deduplicate requests by cache_key within tenant_id via singleflight."""
    regions_by_key: dict[str, list[str]] = {}
    for req in requests:
        key = req["cache_key"]
        region = req["region"]
        if key not in regions_by_key:
            regions_by_key[key] = [region]
        elif region not in regions_by_key[key]:
            regions_by_key[key].append(region)

    unique_keys = sorted(regions_by_key.keys())
    total_requests = len(requests)
    unique_count = len(unique_keys)
    coalesced_count = total_requests - unique_count
    dedup_ratio = round(coalesced_count / total_requests, 4)

    plan_material = {
        "tenant_id": tenant_id,
        "route_pattern": route_pattern,
        "cache_ttl_seconds": cache_ttl_seconds,
        "cache_mode": cache_mode,
        "unique_keys": unique_keys,
        "regions_by_key": {
            key: sorted(regions_by_key[key]) for key in unique_keys
        },
    }
    cache_plan_digest = canonical_sha256(plan_material)

    return {
        "unique_keys": unique_keys,
        "coalesced_count": coalesced_count,
        "dedup_ratio": dedup_ratio,
        "cache_plan_digest": cache_plan_digest,
    }


def compute_latency_metrics(
    *,
    baseline_p95_ms: float,
    optimized_p95_ms: float,
) -> dict[str, Any]:
    """Compute p95 latency reduction percentage and 40% SLA compliance."""
    reduction = (
        (baseline_p95_ms - optimized_p95_ms) / baseline_p95_ms
    ) * 100.0
    p95_reduction_pct = round(reduction, 2)
    return {
        "p95_reduction_pct": p95_reduction_pct,
        "sla_40pct_reduction_met": p95_reduction_pct >= 40.0,
    }
