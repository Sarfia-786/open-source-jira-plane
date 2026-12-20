"""Adapter entrypoint for R40-F53 deterministic release gatekeeper."""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Any

from .release_gatekeeper_schema import parse_release_gatekeeper_request
from .release_gatekeeper_service import evaluate_release_gate


def _validate_identifier(value: str, field_name: str) -> str:
    """Validate that a string identifier is non-empty."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def execute_r40_f53(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Execute R40-F53 deterministic release train freeze gatekeeper."""
    start_perf = time.perf_counter()
    clean_tenant_id = _validate_identifier(tenant_id, "tenant_id")
    clean_actor_id = _validate_identifier(actor_id, "actor_id")
    clean_key = _validate_identifier(idempotency_key, "idempotency_key")
    request = parse_release_gatekeeper_request(payload)
    return evaluate_release_gate(
        tenant_id=clean_tenant_id,
        actor_id=clean_actor_id,
        idempotency_key=clean_key,
        request=request,
        start_perf=start_perf,
    )
