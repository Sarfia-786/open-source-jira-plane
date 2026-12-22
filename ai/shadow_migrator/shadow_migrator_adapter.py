"""Adapter wrapper for R40-F66 (Jira / Linear / Shortcut Shadow-Sync Migrator)."""

from __future__ import annotations

from typing import Any

from .shadow_migrator_service import execute_r40_f66


class ShadowMigratorAdapter:
    """Production domain adapter for R40-F66."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f66(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
