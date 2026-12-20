"""Layer 2 adapter entrypoint for R40-F50 velocity calibrator."""

from __future__ import annotations

from typing import Any

from .velocity_calibrator_schema import validate_calibration_payload
from .velocity_calibrator_service import calibrate_team_velocity


def _require_identifier(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f50(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate inputs and execute R40-F50 team velocity calibration."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_idem = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_calibration_payload(payload)
    return calibrate_team_velocity(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_idem,
        request=request,
    )
