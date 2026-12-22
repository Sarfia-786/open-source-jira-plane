"""Layer 2 adapter exposing execute_r40_f60 for R40-F60."""

from __future__ import annotations

from typing import Any

from ai.dora_telemetry.dora_telemetry_schema import (
    validate_dora_telemetry_payload,
)
from ai.dora_telemetry.dora_telemetry_service import compute_dora_telemetry


def _validate_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def execute_r40_f60(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate inputs and execute the R40-F60 DORA telemetry engine."""
    clean_tenant = _validate_identifier(tenant_id, "tenant_id")
    clean_actor = _validate_identifier(actor_id, "actor_id")
    clean_idem = _validate_identifier(idempotency_key, "idempotency_key")
    request = validate_dora_telemetry_payload(payload)
    return compute_dora_telemetry(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_idem,
        request=request,
    )
