"""Layer 2 adapter for R40-F49 dependency blast radius analysis."""

from __future__ import annotations

from typing import Any

from ai.blast_radius.blast_radius_schema import validate_blast_radius_request
from ai.blast_radius.blast_radius_service import compute_blast_radius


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


def execute_r40_f49(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F49 cross-team dependency blast radius analysis."""
    _validate_context(tenant_id, actor_id, idempotency_key)
    request = validate_blast_radius_request(payload)
    return compute_blast_radius(
        tenant_id=tenant_id.strip(),
        actor_id=actor_id.strip(),
        idempotency_key=idempotency_key.strip(),
        request=request,
    )
