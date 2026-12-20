"""Adapter entrypoint for R40-F62 change-management evidence exporter."""

from __future__ import annotations

from typing import Any

from ai.change_evidence.change_evidence_service import execute_r40_f62


class ChangeEvidenceAdapter:
    """Adapter class delegating execution to execute_r40_f62."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Run R40-F62 change-management evidence export."""
        return execute_r40_f62(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
