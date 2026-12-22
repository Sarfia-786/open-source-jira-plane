"""Adapter wrapper for R40-F70 (Fine-Grained ReBAC Issue & Field-Level ACLs)."""

from __future__ import annotations

from typing import Any

from .rebac_field_acl_service import execute_r40_f70


class RebacFieldAclAdapter:
    """Production domain adapter for R40-F70."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return execute_r40_f70(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
