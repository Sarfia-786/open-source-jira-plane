"""Domain service for R40-F53 deterministic release gatekeeper."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from typing import Any

from .release_gatekeeper_schema import (
    SCHEMA_VERSION,
    ReleaseGatekeeperRequest,
)

FEATURE_ID = "R40-F53"
EVENT_TYPE = "com.kestrel.r40.deterministic_release_train_freeze_gatekeeper.v1"
SLA_TARGET_MS = 250.0
_KEY_DOMAIN_LABEL = b"kestrel:r40:f53:release-gatekeeper:v1"


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to deterministic UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _derive_signing_key(tenant_id: str) -> bytes:
    """Derive a per-tenant HMAC-SHA256 signing key.

    Uses R40_RELEASE_SIGNING_KEY when configured in the environment.
    Otherwise falls back to deterministic per-tenant HKDF-style
    extract-and-expand over SHA-256 without hardcoded secret literals.
    """
    tenant_bytes = tenant_id.encode("utf-8")
    env_key = os.environ.get("R40_RELEASE_SIGNING_KEY", "").strip()
    if env_key:
        return hmac.new(
            env_key.encode("utf-8"),
            _KEY_DOMAIN_LABEL + b":" + tenant_bytes,
            hashlib.sha256,
        ).digest()

    prk = hmac.new(
        _KEY_DOMAIN_LABEL,
        tenant_bytes,
        hashlib.sha256,
    ).digest()
    return hmac.new(
        prk,
        tenant_bytes + b":hmac-key:v1\x01",
        hashlib.sha256,
    ).digest()


def _compute_blocking_reasons(
    request: ReleaseGatekeeperRequest,
) -> list[str]:
    """Evaluate deterministic gate rules and return blocking reasons."""
    reasons: list[str] = []
    if not request.ci_passed:
        reasons.append("ci_failed")
    if not request.security_scan_passed:
        reasons.append("security_scan_failed")
    if not request.qa_signoff:
        reasons.append("qa_signoff_missing")
    if request.freeze_window_active:
        if not request.break_glass_audit_reason:
            reasons.append("break_glass_audit_reason_missing")
        if not request.approver_id:
            reasons.append("approver_id_missing")
    return reasons


def evaluate_release_gate(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: ReleaseGatekeeperRequest,
    start_perf: float | None = None,
) -> dict[str, Any]:
    """Run the release gate state machine and build signed CloudEvent."""
    started = time.perf_counter() if start_perf is None else start_perf

    blocking_reasons = _compute_blocking_reasons(request)
    approved = len(blocking_reasons) == 0
    decision = "APPROVED" if approved else "BLOCKED"
    break_glass_used = bool(request.freeze_window_active and approved)

    domain_state: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "release_tag": request.release_tag,
        "decision": decision,
        "gate_decision": decision,
        "approved": approved,
        "blocking_reasons": blocking_reasons,
        "ci_passed": request.ci_passed,
        "security_scan_passed": request.security_scan_passed,
        "qa_signoff": request.qa_signoff,
        "freeze_window_active": request.freeze_window_active,
        "break_glass_used": break_glass_used,
        "break_glass_audit_reason": request.break_glass_audit_reason,
        "approver_id": request.approver_id,
    }

    digest_sha256 = hashlib.sha256(
        _canonical_json_bytes(domain_state)
    ).hexdigest()

    signing_key = _derive_signing_key(tenant_id)
    signoff_hmac = hmac.new(
        signing_key,
        digest_sha256.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    event_seed = f"{tenant_id}:{idempotency_key}:{FEATURE_ID}".encode("utf-8")
    event_id = hashlib.sha256(event_seed).hexdigest()[:32]
    event_data = {
        **domain_state,
        "digest_sha256": digest_sha256,
        "signoff_hmac": signoff_hmac,
    }

    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:tenant:{tenant_id}:release-gatekeeper",
        "type": EVENT_TYPE,
        "subject": request.release_tag,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "data": event_data,
    }

    measured_latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    sla_met = measured_latency_ms <= SLA_TARGET_MS

    return {
        **event_data,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
    }
