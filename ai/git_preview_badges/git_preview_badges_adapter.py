"""Adapter wrapper for R40-F74 (Git Branch, Commit & Preview-URL Live Badges)."""

from __future__ import annotations

from typing import Any

from .git_preview_badges_service import execute_r40_f74


class GitPreviewBadgesAdapter:
    """Production domain adapter for R40-F74."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f74(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
