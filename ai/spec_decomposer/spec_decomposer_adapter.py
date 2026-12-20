"""Public adapter entrypoint for R40-F41 AI Spec-to-Epic Decomposer."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ai.spec_decomposer.spec_decomposer_schema import validate_request
from ai.spec_decomposer.spec_decomposer_service import decompose_spec


def _require_identifier(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f41(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Execute R40-F41 spec-to-epic decomposition."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_request(payload)
    return decompose_spec(clean_tenant, clean_actor, clean_key, request)
