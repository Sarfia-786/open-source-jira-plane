"""Schema constants and strict validation for R40-F21 edge perf."""

from __future__ import annotations

import math
from typing import Any

FEATURE_ID = "R40-F21"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = (
    "com.kestrel.r40." "edge_caching_streaming_latency_optimization.v1"
)
ENTITY_TABLE = "open_source_jira_plane_perf_benchmark_runs_f21"

DEFAULT_CACHE_TTL_SECONDS = 300
MIN_CACHE_TTL_SECONDS = 1
MAX_CACHE_TTL_SECONDS = 86400


def _validate_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_positive_number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a positive number")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f"{field_name} must be finite and > 0")
    return number


def validate_edge_perf_request(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Validate and normalize R40-F21 input parameters."""
    norm_tenant = _validate_non_empty_str(tenant_id, "tenant_id")
    norm_idem = _validate_non_empty_str(idempotency_key, "idempotency_key")

    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be an integer >= 1")

    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    route_pattern = _validate_non_empty_str(
        payload.get("route_pattern"), "route_pattern"
    )
    if not route_pattern.startswith("/"):
        raise ValueError("route_pattern must start with '/'")

    baseline_p95_ms = _validate_positive_number(
        payload.get("baseline_p95_ms"), "baseline_p95_ms"
    )
    optimized_p95_ms = _validate_positive_number(
        payload.get("optimized_p95_ms"), "optimized_p95_ms"
    )

    ttl_raw = payload.get("cache_ttl_seconds", DEFAULT_CACHE_TTL_SECONDS)
    if isinstance(ttl_raw, bool) or not isinstance(ttl_raw, int):
        raise ValueError("cache_ttl_seconds must be an integer")
    if not (MIN_CACHE_TTL_SECONDS <= ttl_raw <= MAX_CACHE_TTL_SECONDS):
        raise ValueError(
            "cache_ttl_seconds must be between "
            f"{MIN_CACHE_TTL_SECONDS} and {MAX_CACHE_TTL_SECONDS}"
        )

    raw_requests = payload.get("requests")
    if not isinstance(raw_requests, list) or not raw_requests:
        raise ValueError("requests must be a non-empty list of dicts")

    normalized_requests: list[dict[str, str]] = []
    for idx, item in enumerate(raw_requests):
        if not isinstance(item, dict):
            raise ValueError(f"requests[{idx}] must be a dict")
        cache_key = _validate_non_empty_str(
            item.get("cache_key"), f"requests[{idx}].cache_key"
        )
        region_raw = item.get("region", "global")
        if region_raw is None:
            region = "global"
        else:
            region = _validate_non_empty_str(
                region_raw, f"requests[{idx}].region"
            )
        normalized_requests.append({"cache_key": cache_key, "region": region})

    return {
        "tenant_id": norm_tenant,
        "idempotency_key": norm_idem,
        "version": version,
        "route_pattern": route_pattern,
        "baseline_p95_ms": baseline_p95_ms,
        "optimized_p95_ms": optimized_p95_ms,
        "cache_ttl_seconds": ttl_raw,
        "requests": normalized_requests,
    }
