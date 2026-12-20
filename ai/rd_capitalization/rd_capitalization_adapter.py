"""Adapter entrypoint for R40-F64 R&D capitalization ledger."""

from __future__ import annotations

from typing import Any

from .rd_capitalization_service import execute_r40_f64


class RdCapitalizationAdapter:
    """Adapter class delegating execution to execute_r40_f64."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute R40-F64 R&D capitalization classification."""
        return execute_r40_f64(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
