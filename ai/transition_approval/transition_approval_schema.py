"""Schema validation for R40-F61 multi-stage transition approvals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_REQUIRED_ROLES: tuple[str, ...] = ("EM", "SecOps")


@dataclass(frozen=True)
class ApprovalEntry:
    """Single approval submission for a state transition."""

    approver_id: str
    role: str
    delegated_from: str = ""


@dataclass(frozen=True)
class TransitionApprovalInput:
    """Validated request payload for R40-F61 transition approval."""

    schema_version: str
    issue_id: str
    from_state: str
    to_state: str
    requester_id: str
    required_roles: tuple[str, ...]
    approvals: tuple[ApprovalEntry, ...]
    deadlock_hours: float


@dataclass(frozen=True)
class TransitionApprovalResult:
    """Structured result for R40-F61 transition approval evaluation."""

    feature_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    issue_id: str
    transition: str
    quorum_met: bool
    approved_roles: list[str]
    missing_roles: list[str]
    sod_violations: list[str]
    delegated_approvals: list[str]
    deadlock_escalated: bool
    decision: str
    digest_sha256: str
    signature_hmac_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the approval result to a plain dictionary."""
        return {
            "feature_id": self.feature_id,
            "tenant_id": self.tenant_id,
            "actor_id": self.actor_id,
            "idempotency_key": self.idempotency_key,
            "issue_id": self.issue_id,
            "transition": self.transition,
            "quorum_met": self.quorum_met,
            "approved_roles": list(self.approved_roles),
            "missing_roles": list(self.missing_roles),
            "sod_violations": list(self.sod_violations),
            "delegated_approvals": list(self.delegated_approvals),
            "deadlock_escalated": self.deadlock_escalated,
            "decision": self.decision,
            "digest_sha256": self.digest_sha256,
            "signature_hmac_sha256": self.signature_hmac_sha256,
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_required_roles(raw_roles: Any) -> tuple[str, ...]:
    """Validate required_roles as a non-empty list of non-empty strings."""
    if raw_roles is None:
        return DEFAULT_REQUIRED_ROLES
    if not isinstance(raw_roles, list) or len(raw_roles) == 0:
        raise ValueError("required_roles must be a non-empty list of strings")
    cleaned: list[str] = []
    seen: set[str] = set()
    for index, role in enumerate(raw_roles):
        role_str = _require_non_empty_str(role, f"required_roles[{index}]")
        if role_str not in seen:
            seen.add(role_str)
            cleaned.append(role_str)
    return tuple(cleaned)


def _validate_approval_entry(raw_entry: Any, index: int) -> ApprovalEntry:
    """Validate a single approval dict from the payload."""
    if not isinstance(raw_entry, dict):
        raise ValueError(f"approvals[{index}] must be a dict")
    approver_id = _require_non_empty_str(
        raw_entry.get("approver_id"),
        f"approvals[{index}].approver_id",
    )
    role = _require_non_empty_str(
        raw_entry.get("role"),
        f"approvals[{index}].role",
    )
    raw_delegated = raw_entry.get("delegated_from", "")
    if raw_delegated is None:
        delegated_from = ""
    elif isinstance(raw_delegated, str):
        delegated_from = raw_delegated.strip()
    else:
        raise ValueError(f"approvals[{index}].delegated_from must be a string")
    return ApprovalEntry(
        approver_id=approver_id,
        role=role,
        delegated_from=delegated_from,
    )


def validate_transition_approval_payload(
    payload: dict[str, Any],
) -> TransitionApprovalInput:
    """Validate raw R40-F61 payload and return TransitionApprovalInput."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    issue_id = _require_non_empty_str(payload.get("issue_id"), "issue_id")
    from_state = _require_non_empty_str(
        payload.get("from_state"), "from_state"
    )
    to_state = _require_non_empty_str(payload.get("to_state"), "to_state")
    requester_id = _require_non_empty_str(
        payload.get("requester_id"), "requester_id"
    )
    required_roles = _validate_required_roles(payload.get("required_roles"))

    raw_approvals = payload.get("approvals", [])
    if not isinstance(raw_approvals, list):
        raise ValueError("approvals must be a list")
    approvals = tuple(
        _validate_approval_entry(entry, index)
        for index, entry in enumerate(raw_approvals)
    )

    raw_deadlock = payload.get("deadlock_hours", 0.0)
    if isinstance(raw_deadlock, bool) or not isinstance(
        raw_deadlock, (int, float)
    ):
        raise ValueError("deadlock_hours must be a float >= 0")
    deadlock_hours = float(raw_deadlock)
    if deadlock_hours < 0.0:
        raise ValueError("deadlock_hours must be >= 0")

    return TransitionApprovalInput(
        schema_version=schema_version,
        issue_id=issue_id,
        from_state=from_state,
        to_state=to_state,
        requester_id=requester_id,
        required_roles=required_roles,
        approvals=approvals,
        deadlock_hours=deadlock_hours,
    )
