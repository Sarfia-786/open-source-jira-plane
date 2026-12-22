"""Adapter wrapper for R40-F68 (Air-Gapped Helm & Sovereign Postgres Partitioning)."""

from __future__ import annotations

from typing import Any

from .airgapped_helm_service import execute_r40_f68


class AirgappedHelmAdapter:
    """Production domain adapter for R40-F68."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f68(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
