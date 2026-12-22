"""Adapter wrapper for R40-F80 (Autonomous Natural-Language AI Execution)."""

from __future__ import annotations

from typing import Any

from .autonomous_nl_executor_service import execute_r40_f80


class AutonomousNlExecutorAdapter:
    """Production domain adapter for R40-F80."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f80(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
