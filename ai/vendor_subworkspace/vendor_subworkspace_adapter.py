"""Adapter entrypoint for R40-F63 vendor scoped sub-workspace."""

from __future__ import annotations

from typing import Any

from .vendor_subworkspace_service import execute_r40_f63


class VendorSubworkspaceAdapter:
    """Adapter class delegating execution to execute_r40_f63."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute R40-F63 vendor sub-workspace isolation."""
        return execute_r40_f63(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
