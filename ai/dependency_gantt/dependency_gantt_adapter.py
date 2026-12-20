"""Adapter entrypoint for R40-F58 dependency Gantt simulator."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .dependency_gantt_schema import SCHEMA_VERSION
from .dependency_gantt_service import simulate_dependency_gantt


def _require_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def execute_r40_f58(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Execute R40-F58 enforcing schema_version == internal.core.v1."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")

    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)
    if payload.get("schema_version") != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    return simulate_dependency_gantt(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        payload=payload,
    )
