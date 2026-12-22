"""Adapter wrapper for R40-F67 (Custom Work-Item Type & State-Machine Builder)."""

from __future__ import annotations

from typing import Any

from .custom_work_item_service import execute_r40_f67


class CustomWorkItemAdapter:
    """Production domain adapter for R40-F67."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f67(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
