"""Domain service for R40-F61 multi-stage transition approval."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any

from ai.transition_approval.transition_approval_schema import (
    TransitionApprovalResult,
    validate_transition_approval_payload,
)

FEATURE_ID = "R40-F61"
DEADLOCK_THRESHOLD_HOURS = 24.0
SIGNING_SECRET_ENV = "PLANE_R40_SIGNING_SECRET"


def _require_identifier(value: str, name: str) -> str:
    """Validate that an envelope identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _compute_digest(data: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest for canonical JSON."""
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def _compute_signature(tenant_id: str, digest_sha256: str) -> str:
    """Compute HMAC-SHA256 signature using an env-derived secret key."""
    secret = os.environ.get(SIGNING_SECRET_ENV)
    if not secret:
        secret = hashlib.sha256(
            f"{tenant_id}:r40-f61".encode("utf-8")
        ).hexdigest()
    return hmac.new(
        secret.encode("utf-8"),
        digest_sha256.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def execute_r40_f61(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate and evaluate R40-F61 transition approval with SoD checks."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_transition_approval_payload(payload)

    required_role_set = set(request.required_roles)
    valid_role_hits: set[str] = set()
    sod_violations: list[str] = []
    delegated_approvals: list[str] = []

    for entry in request.approvals:
        if entry.delegated_from:
            delegated_approvals.append(entry.approver_id)
        if entry.approver_id == request.requester_id:
            if entry.approver_id not in sod_violations:
                sod_violations.append(entry.approver_id)
            continue
        if entry.role in required_role_set:
            valid_role_hits.add(entry.role)

    approved_roles = [
        role for role in request.required_roles if role in valid_role_hits
    ]
    missing_roles = [
        role for role in request.required_roles if role not in valid_role_hits
    ]

    quorum_met = len(missing_roles) == 0 and len(sod_violations) == 0
    deadlock_escalated = (
        not quorum_met
    ) and request.deadlock_hours >= DEADLOCK_THRESHOLD_HOURS

    if sod_violations:
        decision = "REJECTED_SOD"
    elif quorum_met:
        decision = "APPROVED"
    else:
        decision = "PENDING"

    transition = f"{request.from_state}->{request.to_state}"
    core: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_key,
        "issue_id": request.issue_id,
        "transition": transition,
        "quorum_met": quorum_met,
        "approved_roles": approved_roles,
        "missing_roles": missing_roles,
        "sod_violations": sod_violations,
        "delegated_approvals": delegated_approvals,
        "deadlock_escalated": deadlock_escalated,
        "decision": decision,
    }
    digest_sha256 = _compute_digest(core)
    signature_hmac_sha256 = _compute_signature(clean_tenant, digest_sha256)

    result = TransitionApprovalResult(
        feature_id=FEATURE_ID,
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        issue_id=request.issue_id,
        transition=transition,
        quorum_met=quorum_met,
        approved_roles=approved_roles,
        missing_roles=missing_roles,
        sod_violations=sod_violations,
        delegated_approvals=delegated_approvals,
        deadlock_escalated=deadlock_escalated,
        decision=decision,
        digest_sha256=digest_sha256,
        signature_hmac_sha256=signature_hmac_sha256,
    )
    return result.to_dict()
