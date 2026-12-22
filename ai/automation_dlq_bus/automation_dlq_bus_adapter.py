"""Adapter wrapper for R40-F76 (Event-Driven R03 Automation Webhook & DLQ Bus)."""

from __future__ import annotations

from typing import Any

from .automation_dlq_bus_service import execute_r40_f76


class AutomationDlqBusAdapter:
    """Production domain adapter for R40-F76."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f76(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
