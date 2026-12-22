"""Layer 2 adapter for R40-F48 NL-to-PlaneQL compiler."""

from __future__ import annotations

from typing import Any

from ai.planeql_compiler.planeql_compiler_schema import (
    validate_planeql_request,
)
from ai.planeql_compiler.planeql_compiler_service import compile_planeql


def _validate_context(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
) -> None:
    """Validate required envelope context identifiers."""
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty str")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("actor_id must be a non-empty str")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty str")


def execute_r40_f48(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F48 natural-language PlaneQL compilation."""
    _validate_context(tenant_id, actor_id, idempotency_key)
    request = validate_planeql_request(payload)
    return compile_planeql(
        tenant_id=tenant_id.strip(),
        actor_id=actor_id.strip(),
        idempotency_key=idempotency_key.strip(),
        request=request,
    )
