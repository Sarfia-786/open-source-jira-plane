"""Adapter entrypoint for R40-F44 PR-to-issue scope creep detector."""

from __future__ import annotations

import hmac
import time
from typing import Any

from .scope_creep_schema import ScopeCreepRequest
from .scope_creep_service import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    detect_scope_creep,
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


def execute_r40_f44(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F44 scope creep detector and return governed response."""
    start_ns = time.perf_counter_ns()
    _validate_envelope(tenant_id, actor_id, idempotency_key, payload)

    request = ScopeCreepRequest.from_payload(payload)
    result = detect_scope_creep(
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
        "drift_score": result["drift_score"],
        "scope_creep_detected": result["scope_creep_detected"],
        "out_of_scope_files": result["out_of_scope_files"],
        "total_loc_delta": result["total_loc_delta"],
        "unlinked_pr": result["unlinked_pr"],
        "alert_reasons": result["alert_reasons"],
    }
