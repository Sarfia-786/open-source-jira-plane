"""Adapter wrapper for R40-F78 (Cross-Workspace Velocity & DORA Benchmarks)."""

from __future__ import annotations

from typing import Any

from .dora_benchmarks_service import execute_r40_f78


class DoraBenchmarksAdapter:
    """Production domain adapter for R40-F78."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f78(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
