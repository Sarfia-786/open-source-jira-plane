"""Adapter wrapper for R40-F69 (Public Intake Portal & Deduplicated Feature Voting)."""

from __future__ import annotations

from typing import Any

from .public_intake_voting_service import execute_r40_f69


class PublicIntakeVotingAdapter:
    """Production domain adapter for R40-F69."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f69(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
