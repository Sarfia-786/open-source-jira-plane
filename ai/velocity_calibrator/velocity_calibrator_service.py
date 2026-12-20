"""Service logic for R40-F50 story-point cycle-time calibrator."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from time import perf_counter
from typing import Any

from .velocity_calibrator_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    VelocityCalibrationRequest,
)

SLA_BUDGET_MS = 250.0
CLOUD_EVENT_SOURCE = "urn:kestrel:r40:ai:velocity_calibrator"


def _compute_digest(body: dict[str, Any]) -> str:
    canonical = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _build_cloudevent(
    event_id: str,
    event_time: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": CLOUD_EVENT_SOURCE,
        "type": EVENT_TYPE,
        "time": event_time,
        "datacontenttype": "application/json",
        "data": data,
    }


def calibrate_team_velocity(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: VelocityCalibrationRequest,
) -> dict[str, Any]:
    """Compute per-team private velocity calibration metrics."""
    started = perf_counter()

    items = request.historical_items
    total_hours = sum(item.actual_hours for item in items)
    total_points = sum(item.story_points for item in items)
    total_loc = sum(item.pr_loc for item in items)

    hours_per_point = round(total_hours / total_points, 6)
    pr_loc_normalized_cycle_time = round(total_hours / total_loc, 6)

    abs_errors = [
        abs(item.actual_hours - (item.story_points * hours_per_point))
        for item in items
    ]
    velocity_mae_pct = round((sum(abs_errors) / total_hours) * 100.0, 4)
    sample_count = len(items)

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "team_id": request.team_id,
        "hours_per_point": hours_per_point,
        "pr_loc_normalized_cycle_time": pr_loc_normalized_cycle_time,
        "velocity_mae_pct": velocity_mae_pct,
        "sample_count": sample_count,
        "ic_evaluation_forbidden": True,
    }
    digest_sha256 = _compute_digest(digest_input)

    event_time = datetime.now(timezone.utc).isoformat()
    cloudevent = _build_cloudevent(
        event_id=digest_sha256[:32],
        event_time=event_time,
        data=digest_input,
    )

    measured_latency_ms = round((perf_counter() - started) * 1000.0, 3)
    sla_met = measured_latency_ms <= SLA_BUDGET_MS

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "team_id": request.team_id,
        "hours_per_point": hours_per_point,
        "pr_loc_normalized_cycle_time": pr_loc_normalized_cycle_time,
        "velocity_mae_pct": velocity_mae_pct,
        "sample_count": sample_count,
        "ic_evaluation_forbidden": True,
    }
