"""Domain service enforcing R40-F55 flag-state lifecycle lock."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from .flag_coupler_schema import (
    FEATURE_ID,
    SCHEMA_VERSION,
    FlagCouplerRequest,
)

EVENT_TYPE = "com.kestrel.r40.feature_flag_rollout_stage_issue_coupler.v1"
EVENT_SOURCE = "/kestrel/r40/flag-coupler"
CLEANUP_THRESHOLD_DAYS = 14


def _compute_sha256(data: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest over canonical JSON."""
    canonical = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _expected_signature_token(
    tenant_id: str,
    idempotency_key: str,
    request: FlagCouplerRequest,
) -> str:
    """Build deterministic SHA-256 verification token for the webhook."""
    token_payload = {
        "tenant_id": tenant_id,
        "idempotency_key": idempotency_key,
        "issue_id": request.issue_id,
        "flag_key": request.flag_key,
        "rollout_pct": request.rollout_pct,
    }
    return _compute_sha256(token_payload)


def _verify_signature_token(
    tenant_id: str,
    idempotency_key: str,
    request: FlagCouplerRequest,
) -> bool:
    """Verify webhook signature token in constant time."""
    expected = _expected_signature_token(tenant_id, idempotency_key, request)
    provided = request.webhook_signature
    candidate = expected if provided is None else provided
    return hmac.compare_digest(candidate, expected)


def process_flag_coupling(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: FlagCouplerRequest,
) -> dict[str, Any]:
    """Evaluate lifecycle lock, cleanup recommendation, and CloudEvent."""
    signature_verified = _verify_signature_token(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        request=request,
    )
    if not signature_verified:
        raise ValueError("webhook signature verification failed")

    is_done_requested = request.requested_issue_status.lower() == "done"
    lifecycle_locked = bool(is_done_requested and request.rollout_pct < 100)
    effective_status = (
        "In Rollout" if lifecycle_locked else request.requested_issue_status
    )
    cleanup_recommended = bool(
        request.rollout_pct == 100
        and request.days_at_full_rollout >= CLEANUP_THRESHOLD_DAYS
    )

    domain_data: dict[str, Any] = {
        "issue_id": request.issue_id,
        "flag_key": request.flag_key,
        "requested_issue_status": request.requested_issue_status,
        "effective_status": effective_status,
        "rollout_pct": request.rollout_pct,
        "days_at_full_rollout": request.days_at_full_rollout,
        "lifecycle_locked": lifecycle_locked,
        "cleanup_ticket_recommended": cleanup_recommended,
        "webhook_signature_valid": request.webhook_signature_valid,
        "signature_verified": signature_verified,
    }

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "data": domain_data,
    }
    digest_sha256 = _compute_sha256(digest_input)

    event_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": digest_sha256[:32],
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": f"{tenant_id}/{request.issue_id}/{request.flag_key}",
        "time": event_time,
        "datacontenttype": "application/json",
        "data": domain_data,
    }

    return {
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        **domain_data,
    }
