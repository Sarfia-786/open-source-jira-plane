"""Adapter wrapper for R40-F71 (Native Engineering MCP Server & Scoped Token Vault)."""

from __future__ import annotations

from typing import Any

from .mcp_token_vault_service import execute_r40_f71


class McpTokenVaultAdapter:
    """Production domain adapter for R40-F71."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f71(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
