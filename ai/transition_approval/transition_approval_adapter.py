"""Adapter entrypoint for R40-F61 multi-stage transition approval."""

from __future__ import annotations

from typing import Any

from ai.transition_approval.transition_approval_service import execute_r40_f61


class TransitionApprovalAdapter:
    """Adapter class delegating execution to execute_r40_f61."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Run R40-F61 transition approval evaluation."""
        return execute_r40_f61(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
