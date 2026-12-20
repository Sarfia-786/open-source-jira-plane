"""Adapter wrapper for R40-F72 (Bidirectional R21 Chatwoot Support-to-Bug Bridge)."""

from __future__ import annotations

from typing import Any

from .chatwoot_bridge_service import execute_r40_f72


class ChatwootBridgeAdapter:
    """Production domain adapter for R40-F72."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f72(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
