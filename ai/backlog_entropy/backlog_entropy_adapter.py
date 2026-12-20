"""Public adapter entrypoint for R40-F47 backlog entropy scorer."""

from __future__ import annotations

import time
from typing import Any

from ai.backlog_entropy.backlog_entropy_schema import (
    validate_backlog_entropy_payload,
)
from ai.backlog_entropy.backlog_entropy_service import score_backlog_entropy

SLA_BUDGET_MS = 500.0


def _validate_context_field(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def execute_r40_f47(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F47 backlog entropy scoring and soft-archive workflow."""
    started_ns = time.perf_counter_ns()

    clean_tenant = _validate_context_field(tenant_id, "tenant_id")
    clean_actor = _validate_context_field(actor_id, "actor_id")
    clean_key = _validate_context_field(idempotency_key, "idempotency_key")
    request = validate_backlog_entropy_payload(payload)

    result = score_backlog_entropy(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )

    elapsed_ms = round((time.perf_counter_ns() - started_ns) / 1_000_000.0, 3)
    result["measured_latency_ms"] = elapsed_ms
    result["sla_met"] = elapsed_ms <= SLA_BUDGET_MS
    return result
