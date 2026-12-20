"""Adapter for R40-F13 CloudEvents signing, retry scheduling, and outbox."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any

from integrations.n8n.r03_cloudevents_durable_workflow_bridge_schema import (
    CloudEventInput,
)

DEFAULT_SIGNING_SECRET = "plane-r40-outbox-ephemeral"
BASE_BACKOFF_MS = 1000
MAX_BACKOFF_MS = 60000
OUTBOX_STATUS_ENQUEUED = "ENQUEUED"
OUTBOX_STATUS_SPOOLED = "SPOOLED_LOCAL_FALLBACK"

_LOCAL_FALLBACK_SPOOL: list[dict[str, Any]] = []


def resolve_signing_secret() -> str:
    """Resolve the HMAC-SHA256 signing secret from environment variables."""
    return os.environ.get("PLANE_CLOUDEVENTS_SIGNING_SECRET") or (
        os.environ.get("PLANE_CORE_AUTH_SECRET", DEFAULT_SIGNING_SECRET)
    )


def build_cloudevent_envelope(
    *,
    tenant_id: str,
    workflow_id: str,
    event: CloudEventInput,
) -> dict[str, Any]:
    """Construct a strict CloudEvents 1.0 envelope dictionary."""
    return {
        "specversion": "1.0",
        "id": event.event_id,
        "source": event.source,
        "type": event.type,
        "datacontenttype": "application/json",
        "subject": f"{tenant_id}:{workflow_id}",
        "data": event.data,
    }


def sign_cloudevent_envelope(
    envelope: dict[str, Any],
    secret: str | None = None,
) -> str:
    """Sign a canonical JSON CloudEvents envelope with HMAC-SHA256."""
    signing_key = (
        secret if secret is not None else resolve_signing_secret()
    ).encode("utf-8")
    canonical = json.dumps(
        envelope,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(signing_key, canonical, hashlib.sha256).hexdigest()


def compute_retry_schedule(
    *,
    tenant_id: str,
    idempotency_key: str,
    event_id: str,
    max_retries: int,
) -> list[dict[str, int]]:
    """Compute exponential backoff retry schedule with SHA-256 jitter."""
    schedule: list[dict[str, int]] = []
    for attempt in range(1, max_retries + 1):
        base_delay_ms = min(
            BASE_BACKOFF_MS * (2 ** (attempt - 1)),
            MAX_BACKOFF_MS,
        )
        seed = f"{tenant_id}:{idempotency_key}:{event_id}:{attempt}"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        jitter_cap = max(1, base_delay_ms // 4)
        jitter_ms = int(digest[:8], 16) % jitter_cap
        schedule.append(
            {
                "attempt": attempt,
                "base_delay_ms": base_delay_ms,
                "jitter_ms": jitter_ms,
                "delay_ms": base_delay_ms + jitter_ms,
            }
        )
    return schedule


def build_outbox_entries(
    *,
    tenant_id: str,
    idempotency_key: str,
    workflow_id: str,
    target_connector: str,
    events: tuple[CloudEventInput, ...],
    degraded_mode: bool = False,
) -> list[dict[str, Any]]:
    """Build signed transactional outbox entries, spooling on degraded mode."""
    secret = resolve_signing_secret()
    status = OUTBOX_STATUS_SPOOLED if degraded_mode else OUTBOX_STATUS_ENQUEUED
    entries: list[dict[str, Any]] = []
    for event in events:
        envelope = build_cloudevent_envelope(
            tenant_id=tenant_id,
            workflow_id=workflow_id,
            event=event,
        )
        signature = sign_cloudevent_envelope(envelope, secret=secret)
        retry_schedule = compute_retry_schedule(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            event_id=event.event_id,
            max_retries=event.max_retries,
        )
        outbox_seed = (
            f"{tenant_id}:{idempotency_key}:{workflow_id}:{event.event_id}"
        )
        outbox_id = hashlib.sha256(outbox_seed.encode("utf-8")).hexdigest()[
            :24
        ]
        entry: dict[str, Any] = {
            "outbox_id": outbox_id,
            "tenant_id": tenant_id,
            "workflow_id": workflow_id,
            "target_connector": target_connector,
            "outbox_status": status,
            "envelope": envelope,
            "signature": signature,
            "signature_algorithm": "HMAC-SHA256",
            "max_retries": event.max_retries,
            "retry_schedule": retry_schedule,
        }
        entries.append(entry)
        if degraded_mode:
            _LOCAL_FALLBACK_SPOOL.append(entry)
    return entries


def get_local_spool_snapshot() -> list[dict[str, Any]]:
    """Return a shallow copy of locally spooled degraded-mode entries."""
    return list(_LOCAL_FALLBACK_SPOOL)
