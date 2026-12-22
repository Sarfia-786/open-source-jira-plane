"""Adapter interface for R40-F65 immutable WORM audit log sink."""

from typing import Any

from .worm_audit_log_service import execute_r40_f65


class WormAuditLogAdapter:
    """Adapter delegating execution requests to execute_r40_f65."""

    def run(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Run R40-F65 audit log chaining and return the result dict."""
        return execute_r40_f65(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )
