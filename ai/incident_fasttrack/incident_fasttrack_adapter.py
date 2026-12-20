"""Adapter entrypoint for R40-F57 incident-to-hotfix fast-track."""

from __future__ import annotations

from typing import Any

from ai.incident_fasttrack.incident_fasttrack_schema import (
    validate_incident_fasttrack_payload,
)
from ai.incident_fasttrack.incident_fasttrack_service import (
    process_incident_fasttrack,
)


def _require_identifier(value: str, name: str) -> str:
    """Validate that an adapter envelope identifier is non-empty."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f57(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate and execute R40-F57 incident-to-hotfix fast-track."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_incident_fasttrack_payload(payload)
    return process_incident_fasttrack(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        request=request,
    )
