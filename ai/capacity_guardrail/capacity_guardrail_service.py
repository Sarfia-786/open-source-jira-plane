"""Domain service for R40-F52 capacity burnout guardrail."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from ai.capacity_guardrail.capacity_guardrail_schema import (
    SCHEMA_VERSION,
    CapacityGuardrailRequest,
)

FEATURE_ID = "R40-F52"
EVENT_TYPE = (
    "com.kestrel.r40." "holiday_ooo_aware_capacity_burnout_guardrail.v1"
)
BURNOUT_THRESHOLD_PCT = 110.0
MAX_UTILIZATION_PCT_FALLBACK = 999.99
SLA_TARGET_MS = 500.0


def _derive_event_id(
    tenant_id: str,
    idempotency_key: str,
) -> str:
    """Derive a deterministic CloudEvent identifier from SHA-256."""
    material = f"{FEATURE_ID}:{tenant_id}:{idempotency_key}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()[:32]


def _compute_digest(payload: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical JSON."""
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_capacity_guardrail(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: CapacityGuardrailRequest,
) -> dict[str, Any]:
    """Evaluate sprint capacity utilization and burnout risk."""
    start = time.perf_counter()

    manual_override_applied = request.manual_capacity_override is not None
    if request.manual_capacity_override is not None:
        effective_capacity = request.manual_capacity_override
    else:
        effective_capacity = max(
            0.0,
            request.base_capacity_points
            - request.ooo_deduction_points
            - request.oncall_deduction_points,
        )

    effective_capacity = round(effective_capacity, 4)

    if effective_capacity > 0.0:
        utilization_pct = round(
            (request.planned_points / effective_capacity) * 100.0,
            2,
        )
    elif request.planned_points == 0.0:
        utilization_pct = 0.0
    else:
        utilization_pct = MAX_UTILIZATION_PCT_FALLBACK

    burnout_alert = utilization_pct > BURNOUT_THRESHOLD_PCT

    domain_output: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "sprint_id": request.sprint_id,
        "planned_points": round(request.planned_points, 4),
        "effective_capacity_points": effective_capacity,
        "utilization_pct": utilization_pct,
        "burnout_alert": burnout_alert,
        "manual_override_applied": manual_override_applied,
        "consecutive_high_load_sprints": (
            request.consecutive_high_load_sprints
        ),
        "opt_in_privacy_aggregated": True,
    }

    digest_sha256 = _compute_digest(
        {
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            **domain_output,
        }
    )

    event_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": _derive_event_id(tenant_id, idempotency_key),
        "source": f"/kestrel/{tenant_id}/ai/capacity_guardrail",
        "type": EVENT_TYPE,
        "subject": FEATURE_ID,
        "time": event_time,
        "datacontenttype": "application/json",
        "data": {
            **domain_output,
            "digest_sha256": digest_sha256,
        },
    }

    measured_latency_ms = round(
        (time.perf_counter() - start) * 1000.0,
        3,
    )
    sla_met = measured_latency_ms <= SLA_TARGET_MS

    return {
        **domain_output,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
    }
