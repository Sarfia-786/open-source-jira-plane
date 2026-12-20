"""Adapter entrypoint for R40-F59 cycle rollover taxonomy."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .cycle_rollover_schema import SCHEMA_VERSION
from .cycle_rollover_service import analyze_cycle_rollover


def _require_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def execute_r40_f59(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Execute R40-F59 enforcing schema_version == internal.core.v1."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")

    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)
    if payload.get("schema_version") != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    return analyze_cycle_rollover(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        payload=payload,
    )
