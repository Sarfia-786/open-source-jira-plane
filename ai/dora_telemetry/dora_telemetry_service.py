"""Core computation service for R40-F60 DORA metrics telemetry."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from ai.dora_telemetry.dora_telemetry_schema import (
    SCHEMA_VERSION,
    DoraTelemetryRequest,
)

FEATURE_ID = "R40-F60"
EVENT_TYPE = "com.kestrel.r40.dora_metrics_native_telemetry_engine.v1"
EVENT_SOURCE = "urn:kestrel:r40:f60:dora-telemetry"
SLA_TARGET_MS = 500.0


def _sha256_hex(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _classify_dora_tier(
    deployment_count: int,
    deployment_frequency_per_week: float,
    lead_time_hours_avg: float,
    change_failure_rate_pct: float,
    mttr_hours_avg: float,
) -> str:
    """Assign a DORA performance tier from the four computed metrics."""
    if deployment_count == 0:
        return "low"
    if (
        deployment_frequency_per_week >= 7.0
        and lead_time_hours_avg <= 24.0
        and change_failure_rate_pct <= 15.0
        and mttr_hours_avg <= 1.0
    ):
        return "elite"
    if (
        deployment_frequency_per_week >= 1.0
        and lead_time_hours_avg <= 168.0
        and change_failure_rate_pct <= 15.0
        and mttr_hours_avg <= 24.0
    ):
        return "high"
    if (
        deployment_frequency_per_week >= 0.25
        and lead_time_hours_avg <= 720.0
        and change_failure_rate_pct <= 30.0
        and mttr_hours_avg <= 168.0
    ):
        return "medium"
    return "low"


def compute_dora_telemetry(
    *,
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: DoraTelemetryRequest,
) -> dict[str, Any]:
    """Compute aggregated team DORA metrics, digest, and CloudEvent."""
    start = time.perf_counter()

    deployments = request.deployments
    deployment_count = len(deployments)
    period_weeks = request.period_days / 7.0
    deployment_frequency_per_week = round(deployment_count / period_weeks, 4)

    if deployment_count > 0:
        lead_time_hours_avg = round(
            sum(d.lead_time_hours for d in deployments) / deployment_count,
            4,
        )
    else:
        lead_time_hours_avg = 0.0

    failed_deployments = [d for d in deployments if d.failed]
    failed_deployment_count = len(failed_deployments)

    if deployment_count > 0:
        change_failure_rate_pct = round(
            (failed_deployment_count / deployment_count) * 100.0, 4
        )
    else:
        change_failure_rate_pct = 0.0

    mttr_values = [
        d.mttr_hours for d in failed_deployments if d.mttr_hours is not None
    ]
    if mttr_values:
        mttr_hours_avg = round(sum(mttr_values) / len(mttr_values), 4)
    else:
        mttr_hours_avg = 0.0

    commit_sha_fallback_count = sum(
        1 for d in deployments if d.branch_name is None
    )

    dora_tier = _classify_dora_tier(
        deployment_count=deployment_count,
        deployment_frequency_per_week=deployment_frequency_per_week,
        lead_time_hours_avg=lead_time_hours_avg,
        change_failure_rate_pct=change_failure_rate_pct,
        mttr_hours_avg=mttr_hours_avg,
    )

    domain_output: dict[str, Any] = {
        "team_id": request.team_id,
        "period_days": request.period_days,
        "deployment_count": deployment_count,
        "failed_deployment_count": failed_deployment_count,
        "deployment_frequency_per_week": deployment_frequency_per_week,
        "lead_time_hours_avg": lead_time_hours_avg,
        "change_failure_rate_pct": change_failure_rate_pct,
        "mttr_hours_avg": mttr_hours_avg,
        "dora_tier": dora_tier,
        "commit_sha_fallback_count": commit_sha_fallback_count,
        "aggregated_team_metrics_only": True,
    }

    digest_input: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "metrics": domain_output,
    }
    digest_sha256 = _sha256_hex(digest_input)

    event_id = _sha256_hex(
        {
            "feature_id": FEATURE_ID,
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
        }
    )[:32]
    event_time = datetime.now(timezone.utc).isoformat()
    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": event_id,
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": f"team/{request.team_id}",
        "time": event_time,
        "datacontenttype": "application/json",
        "data": domain_output,
    }

    measured_latency_ms = round((time.perf_counter() - start) * 1000.0, 4)
    sla_met = measured_latency_ms <= SLA_TARGET_MS

    result: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
    }
    result.update(domain_output)
    return result
