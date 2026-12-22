"""Adapter entrypoint for R40-F51 Monte Carlo sprint forecaster."""

from __future__ import annotations

from typing import Any

from ai.montecarlo_forecaster.montecarlo_forecaster_schema import (
    validate_montecarlo_payload,
)
from ai.montecarlo_forecaster.montecarlo_forecaster_service import (
    run_montecarlo_forecast,
)


def _require_non_empty_str(name: str, value: str) -> str:
    """Validate that a context identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f51(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate inputs and execute R40-F51 Monte Carlo forecast."""
    clean_tenant = _require_non_empty_str("tenant_id", tenant_id)
    clean_actor = _require_non_empty_str("actor_id", actor_id)
    clean_key = _require_non_empty_str(
        "idempotency_key",
        idempotency_key,
    )
    request = validate_montecarlo_payload(payload)
    return run_montecarlo_forecast(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )
