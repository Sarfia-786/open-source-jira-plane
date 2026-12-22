"""Adapter wrapper for R40-F77 (Tech-Debt & Code-Churn Hotspot Overlay)."""

from __future__ import annotations

from typing import Any

from .tech_debt_churn_service import execute_r40_f77


class TechDebtChurnAdapter:
    """Production domain adapter for R40-F77."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f77(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
