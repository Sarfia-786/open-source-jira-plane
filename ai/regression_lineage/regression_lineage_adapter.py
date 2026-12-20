"""Adapter entrypoint for R40-F45 regression lineage execution."""

from __future__ import annotations

from typing import Any

from .regression_lineage_schema import validate_regression_lineage_payload
from .regression_lineage_service import analyze_regression_lineage


def execute_r40_f45(
    payload: dict[str, Any],
    *,
    tenant_id: str = "",
    actor_id: str = "",
    idempotency_key: str = "",
) -> dict[str, Any]:
    """Validate and execute the R40-F45 regression lineage workflow."""
    request = validate_regression_lineage_payload(payload)
    result = analyze_regression_lineage(request)
    result.setdefault("feature_id", "R40-F45")
    if tenant_id:
        result["tenant_id"] = tenant_id
    if actor_id:
        result["actor_id"] = actor_id
    if idempotency_key:
        result["idempotency_key"] = idempotency_key
    return result


__all__ = ["execute_r40_f45"]
