"""Adapter wrapper for R40-F73 (Local-First Offline Sync Engine (IndexedDB + CRDT))."""

from __future__ import annotations

from typing import Any

from .offline_crdt_sync_service import execute_r40_f73


class OfflineCrdtSyncAdapter:
    """Production domain adapter for R40-F73."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f73(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
