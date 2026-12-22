"""Adapter entrypoint for R40-F26 branded email edge pipeline."""

from __future__ import annotations

from typing import Any

from comms.email.r25_branded_email_edge_inbound_reply_pipe_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_ENQUEUE_MS,
)
from comms.email.r25_branded_email_edge_inbound_reply_pipe_service import (
    process_branded_email_edge,
)


class R25BrandedEmailEdgeAdapter:
    """Adapter wrapping the R40-F26 branded email edge service."""

    feature_id = FEATURE_ID
    schema_version = SCHEMA_VERSION
    event_type = EVENT_TYPE
    sla_enqueue_ms = SLA_ENQUEUE_MS

    def __init__(
        self,
        *,
        private_key_pem: bytes | None = None,
        public_key_pem: bytes | None = None,
        reply_secret: bytes | None = None,
    ) -> None:
        self._private_key_pem = private_key_pem
        self._public_key_pem = public_key_pem
        self._reply_secret = reply_secret

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute R40-F26 branded email edge processing."""
        return process_branded_email_edge(
            tenant_id=tenant_id,
            actor_id=actor_id,
            payload=payload,
            private_key_pem=self._private_key_pem,
            public_key_pem=self._public_key_pem,
            reply_secret=self._reply_secret,
        )


def execute_r40_f26(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Module-level entrypoint for R40-F26 branded email edge execution."""
    return R25BrandedEmailEdgeAdapter().execute(tenant_id, actor_id, payload)
