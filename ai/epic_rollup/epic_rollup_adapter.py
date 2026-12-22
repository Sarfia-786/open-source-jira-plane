"""Adapter entrypoint for R40-F56 multi-repo epic rollup tracker."""

from __future__ import annotations

from typing import Any

from ai.epic_rollup.epic_rollup_schema import validate_epic_rollup_payload
from ai.epic_rollup.epic_rollup_service import compute_epic_rollup


def _require_identifier(value: str, name: str) -> str:
    """Validate that an adapter envelope identifier is non-empty."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f56(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate and execute R40-F56 multi-repo epic rollup tracking."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_epic_rollup_payload(payload)
    return compute_epic_rollup(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )
