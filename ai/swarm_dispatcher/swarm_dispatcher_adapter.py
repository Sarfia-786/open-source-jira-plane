"""Adapter entrypoint for R40-F43 autonomous R11 coding swarm dispatcher."""

from __future__ import annotations

import hmac
import time
from typing import Any

from .swarm_dispatcher_schema import SwarmDispatchRequest
from .swarm_dispatcher_service import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    dispatch_issue,
)

SLA_THRESHOLD_MS = 250.0


def _validate_envelope(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> None:
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("actor_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    provided_version = payload.get("schema_version")
    if not isinstance(provided_version, str) or not hmac.compare_digest(
        provided_version.encode("utf-8"), SCHEMA_VERSION.encode("utf-8")
    ):
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")


def execute_r40_f43(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F43 swarm dispatch gate and return governed response."""
    start_ns = time.perf_counter_ns()
    _validate_envelope(tenant_id, actor_id, idempotency_key, payload)

    request = SwarmDispatchRequest.from_payload(payload)
    result = dispatch_issue(
        tenant_id=tenant_id.strip(),
        actor_id=actor_id.strip(),
        idempotency_key=idempotency_key.strip(),
        request=request,
    )

    elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000.0, 3)
    sla_met = elapsed_ms <= SLA_THRESHOLD_MS

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": result["cloudevent"],
        "digest_sha256": result["digest_sha256"],
        "sla_met": sla_met,
        "measured_latency_ms": elapsed_ms,
        "readiness_score": result["readiness_score"],
        "dispatch_approved": result["dispatch_approved"],
        "budget_remaining_tokens": result["budget_remaining_tokens"],
        "dispatch_plan": result["dispatch_plan"],
    }
