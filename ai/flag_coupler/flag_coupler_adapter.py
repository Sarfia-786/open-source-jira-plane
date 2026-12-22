"""Adapter exposing the R40-F55 Layer 2 execution contract."""

from __future__ import annotations

import time
from typing import Any

from .flag_coupler_schema import (
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_flag_coupler_payload,
)
from .flag_coupler_service import process_flag_coupling

SLA_BUDGET_MS = 50.0


def _validate_context_field(value: Any, name: str) -> str:
    """Validate execution context identifier fields."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-empty string"
        raise ValueError(msg)
    return value.strip()


def execute_r40_f55(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F55 flag rollout stage to issue lifecycle coupler."""
    start = time.perf_counter()

    clean_tenant = _validate_context_field(tenant_id, "tenant_id")
    clean_actor = _validate_context_field(actor_id, "actor_id")
    clean_idem = _validate_context_field(idempotency_key, "idempotency_key")

    request = validate_flag_coupler_payload(payload)
    service_result = process_flag_coupling(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_idem,
        request=request,
    )

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
    sla_met = elapsed_ms <= SLA_BUDGET_MS

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_idem,
        "sla_met": sla_met,
        "measured_latency_ms": elapsed_ms,
        **service_result,
    }
