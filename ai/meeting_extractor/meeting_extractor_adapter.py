"""Public adapter entrypoint for R40-F46 meeting action extractor."""

from __future__ import annotations

import time
from typing import Any

from ai.meeting_extractor.meeting_extractor_schema import (
    validate_meeting_extractor_payload,
)
from ai.meeting_extractor.meeting_extractor_service import extract_action_items

SLA_BUDGET_MS = 500.0


def _validate_context_field(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def execute_r40_f46(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F46 meeting-to-action-item extraction workflow."""
    started_ns = time.perf_counter_ns()

    clean_tenant = _validate_context_field(tenant_id, "tenant_id")
    clean_actor = _validate_context_field(actor_id, "actor_id")
    clean_key = _validate_context_field(idempotency_key, "idempotency_key")
    request = validate_meeting_extractor_payload(payload)

    result = extract_action_items(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )

    elapsed_ms = round((time.perf_counter_ns() - started_ns) / 1_000_000.0, 3)
    result["measured_latency_ms"] = elapsed_ms
    result["sla_met"] = elapsed_ms <= SLA_BUDGET_MS
    return result
