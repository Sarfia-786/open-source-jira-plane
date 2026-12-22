"""Domain service for R40-F56 multi-repo epic rollup tracker."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from ai.epic_rollup.epic_rollup_schema import (
    SCHEMA_VERSION,
    EpicRollupRequest,
)

FEATURE_ID = "R40-F56"
EVENT_TYPE = "com.kestrel.r40.multi_repo_epic_rollup_milestone_tracker.v1"
EVENT_SOURCE = "/kestrel/r40/epic-rollup"
RECONCILIATION_LAG_THRESHOLD = 15.0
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


def compute_epic_rollup(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: EpicRollupRequest,
) -> dict[str, Any]:
    """Aggregate authorized repo progress and build CloudEvent output."""
    start = time.perf_counter()

    authorized_repos = [r for r in request.repos if r.authorized is True]
    unauthorized_repos_excluded = [
        r.repo_name for r in request.repos if r.authorized is not True
    ]

    completed_issues = sum(r.completed_issues for r in authorized_repos)
    total_issues = sum(r.total_issues for r in authorized_repos)
    completion_pct = (
        round((completed_issues / total_issues) * 100.0, 2)
        if total_issues > 0
        else 0.0
    )
    reconciliation_triggered = bool(
        request.webhook_lag_minutes > RECONCILIATION_LAG_THRESHOLD
    )

    domain_outputs: dict[str, Any] = {
        "epic_id": request.epic_id,
        "authorized_repo_count": len(authorized_repos),
        "unauthorized_repos_excluded": unauthorized_repos_excluded,
        "completed_issues": completed_issues,
        "total_issues": total_issues,
        "completion_pct": completion_pct,
        "webhook_lag_minutes": request.webhook_lag_minutes,
        "reconciliation_triggered": reconciliation_triggered,
    }

    digest_payload: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        **domain_outputs,
    }
    digest_sha256 = _compute_digest(digest_payload)

    timestamp = datetime.now(timezone.utc).isoformat()
    event_id = digest_sha256[:32]
    cloudevent = _build_cloudevent(
        event_id=event_id,
        subject=request.epic_id,
        timestamp=timestamp,
        data={**digest_payload, "digest_sha256": digest_sha256},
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
