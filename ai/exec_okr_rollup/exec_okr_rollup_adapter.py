"""Adapter wrapper for R40-F75 (Executive Portfolio & OKR Outcome Rollup)."""

from __future__ import annotations

from typing import Any

from .exec_okr_rollup_service import execute_r40_f75


class ExecOkrRollupAdapter:
    """Production domain adapter for R40-F75."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f75(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
