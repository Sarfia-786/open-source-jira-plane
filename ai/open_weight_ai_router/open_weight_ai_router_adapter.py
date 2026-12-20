"""Adapter wrapper for R40-F79 (Open-Weight AI Model Research)."""

from __future__ import annotations

from typing import Any

from .open_weight_ai_router_service import execute_r40_f79


class OpenWeightAiRouterAdapter:
    """Production domain adapter for R40-F79."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f79(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
