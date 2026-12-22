"""Domain service for R40-F57 incident-to-hotfix fast-track."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from ai.incident_fasttrack.incident_fasttrack_schema import (
    SCHEMA_VERSION,
    IncidentFastTrackRequest,
)

FEATURE_ID = "R40-F57"
EVENT_TYPE = "com.kestrel.r40.incident_to_hotfix_fast_track_sla_timer.v1"
EVENT_SOURCE = "/kestrel/r40/incident-fasttrack"
SEVERITY_RANK: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
SLA_RESPONSE_MINUTES: dict[str, int] = {
    "P0": 2,
    "P1": 15,
    "P2": 60,
    "P3": 240,
}
SLA_LATENCY_MS = 2000.0


def _compute_digest(data: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest for canonical JSON."""
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def _build_cloudevent(
    event_id: str,
    subject: str,
    timestamp: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Build a CloudEvents 1.0 compliant envelope."""
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": subject,
        "time": timestamp,
        "datacontenttype": "application/json",
        "data": data,
    }


def _build_timeline(
    request: IncidentFastTrackRequest,
    hotfix_spawned: bool,
    bypass_freeze_lane: bool,
    sla_response_minutes: int,
    timestamp: str,
) -> list[dict[str, Any]]:
    """Construct structured incident fast-track timeline entries."""
    timeline: list[dict[str, Any]] = [
        {
            "step": 1,
            "event": "incident_received",
            "timestamp": timestamp,
            "severity": request.severity,
            "service_name": request.service_name,
        },
        {
            "step": 2,
            "event": "alert_fatigue_filter_evaluated",
            "timestamp": timestamp,
            "severity_threshold": request.severity_threshold,
            "passed": hotfix_spawned,
        },
    ]
    next_step = 3
    if hotfix_spawned:
        timeline.append(
            {
                "step": next_step,
                "event": "hotfix_lane_spawned",
                "timestamp": timestamp,
                "bypass_freeze_lane": bypass_freeze_lane,
            }
        )
        next_step += 1
        if bypass_freeze_lane:
            timeline.append(
                {
                    "step": next_step,
                    "event": "freeze_window_bypassed",
                    "timestamp": timestamp,
                    "freeze_window_active": True,
                }
            )
            next_step += 1
    timeline.append(
        {
            "step": next_step,
            "event": "sla_timer_initialized",
            "timestamp": timestamp,
            "sla_response_minutes": sla_response_minutes,
        }
    )
    return timeline


def process_incident_fasttrack(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: IncidentFastTrackRequest,
) -> dict[str, Any]:
    """Evaluate severity threshold and spawn fast-track hotfix lane."""
    start = time.perf_counter()

    incident_rank = SEVERITY_RANK[request.severity]
    threshold_rank = SEVERITY_RANK[request.severity_threshold]
    hotfix_spawned = incident_rank <= threshold_rank
    bypass_freeze_lane = bool(hotfix_spawned and request.freeze_window_active)
    sla_response_minutes = SLA_RESPONSE_MINUTES[request.severity]
    timestamp = datetime.now(timezone.utc).isoformat()

    incident_timeline = _build_timeline(
        request=request,
        hotfix_spawned=hotfix_spawned,
        bypass_freeze_lane=bypass_freeze_lane,
        sla_response_minutes=sla_response_minutes,
        timestamp=timestamp,
    )

    domain_outputs: dict[str, Any] = {
        "incident_id": request.incident_id,
        "severity": request.severity,
        "service_name": request.service_name,
        "summary": request.summary,
        "freeze_window_active": request.freeze_window_active,
        "severity_threshold": request.severity_threshold,
        "hotfix_spawned": hotfix_spawned,
        "bypass_freeze_lane": bypass_freeze_lane,
        "sla_response_minutes": sla_response_minutes,
        "incident_timeline": incident_timeline,
    }

    digest_payload: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "incident_id": request.incident_id,
        "severity": request.severity,
        "service_name": request.service_name,
        "summary": request.summary,
        "freeze_window_active": request.freeze_window_active,
        "severity_threshold": request.severity_threshold,
        "hotfix_spawned": hotfix_spawned,
        "bypass_freeze_lane": bypass_freeze_lane,
        "sla_response_minutes": sla_response_minutes,
    }
    digest_sha256 = _compute_digest(digest_payload)

    event_id = digest_sha256[:32]
    cloudevent = _build_cloudevent(
        event_id=event_id,
        subject=request.incident_id,
        timestamp=timestamp,
        data={**domain_outputs, "digest_sha256": digest_sha256},
    )

    measured_latency_ms = round((time.perf_counter() - start) * 1000.0, 4)
    sla_met = measured_latency_ms <= SLA_LATENCY_MS

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
        **domain_outputs,
    }
