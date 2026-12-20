"""Adapter entrypoint for R40-F52 capacity burnout guardrail."""

from __future__ import annotations

from typing import Any

from ai.capacity_guardrail.capacity_guardrail_schema import (
    validate_capacity_guardrail_payload,
)
from ai.capacity_guardrail.capacity_guardrail_service import (
    run_capacity_guardrail,
)


def _require_non_empty_str(name: str, value: str) -> str:
    """Validate that a context identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f52(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate inputs and execute R40-F52 capacity guardrail check."""
    clean_tenant = _require_non_empty_str("tenant_id", tenant_id)
    clean_actor = _require_non_empty_str("actor_id", actor_id)
    clean_key = _require_non_empty_str(
        "idempotency_key",
        idempotency_key,
    )
    request = validate_capacity_guardrail_payload(payload)
    return run_capacity_guardrail(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )
