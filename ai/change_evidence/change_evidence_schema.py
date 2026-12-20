"""Schema validation for R40-F62 change-management evidence export."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
VALID_AUDIT_FRAMEWORKS: frozenset[str] = frozenset(
    {"SOC2", "ISO27001", "BOTH"}
)


@dataclass(frozen=True)
class ChangeRecord:
    """Single change record included in an audit evidence bundle."""

    ticket_id: str
    pr_id: str
    pr_reviewed: bool
    ci_passed: bool
    deploy_id: str
    approver_id: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the change record to a plain dictionary."""
        return {
            "ticket_id": self.ticket_id,
            "pr_id": self.pr_id,
            "pr_reviewed": self.pr_reviewed,
            "ci_passed": self.ci_passed,
            "deploy_id": self.deploy_id,
            "approver_id": self.approver_id,
        }


@dataclass(frozen=True)
class ChangeEvidenceInput:
    """Validated request payload for R40-F62 change evidence export."""

    schema_version: str
    audit_framework: str
    release_id: str
    changes: tuple[ChangeRecord, ...]


@dataclass(frozen=True)
class ChangeEvidenceResult:
    """Structured result for R40-F62 change evidence export."""

    feature_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    audit_framework: str
    release_id: str
    total_changes: int
    compliant_changes: int
    completeness_pct: float
    pre_audit_lint_findings: list[dict[str, str]]
    audit_ready: bool
    bundle_merkle_root: str
    digest_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the evidence export result to a plain dictionary."""
        return {
            "feature_id": self.feature_id,
            "tenant_id": self.tenant_id,
            "actor_id": self.actor_id,
            "idempotency_key": self.idempotency_key,
            "audit_framework": self.audit_framework,
            "release_id": self.release_id,
            "total_changes": self.total_changes,
            "compliant_changes": self.compliant_changes,
            "completeness_pct": self.completeness_pct,
            "pre_audit_lint_findings": [
                dict(finding) for finding in self.pre_audit_lint_findings
            ],
            "audit_ready": self.audit_ready,
            "bundle_merkle_root": self.bundle_merkle_root,
            "digest_sha256": self.digest_sha256,
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_str(value: Any, field_name: str) -> str:
    """Validate that a field is a string (empty values allowed for lint)."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    return value.strip()


def _require_bool(value: Any, field_name: str) -> bool:
    """Validate that a field is strictly a boolean."""
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a bool")
    return value


def _validate_change_record(raw_change: Any, index: int) -> ChangeRecord:
    """Validate a single change entry from the payload."""
    if not isinstance(raw_change, dict):
        raise ValueError(f"changes[{index}] must be a dict")
    ticket_id = _require_non_empty_str(
        raw_change.get("ticket_id"), f"changes[{index}].ticket_id"
    )
    pr_id = _require_non_empty_str(
        raw_change.get("pr_id"), f"changes[{index}].pr_id"
    )
    pr_reviewed = _require_bool(
        raw_change.get("pr_reviewed"), f"changes[{index}].pr_reviewed"
    )
    ci_passed = _require_bool(
        raw_change.get("ci_passed"), f"changes[{index}].ci_passed"
    )
    deploy_id = _require_str(
        raw_change.get("deploy_id"), f"changes[{index}].deploy_id"
    )
    approver_id = _require_str(
        raw_change.get("approver_id"), f"changes[{index}].approver_id"
    )
    return ChangeRecord(
        ticket_id=ticket_id,
        pr_id=pr_id,
        pr_reviewed=pr_reviewed,
        ci_passed=ci_passed,
        deploy_id=deploy_id,
        approver_id=approver_id,
    )


def validate_change_evidence_payload(
    payload: dict[str, Any],
) -> ChangeEvidenceInput:
    """Validate raw R40-F62 payload and return ChangeEvidenceInput."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    audit_framework = payload.get("audit_framework")
    if (
        not isinstance(audit_framework, str)
        or audit_framework not in VALID_AUDIT_FRAMEWORKS
    ):
        raise ValueError(
            "audit_framework must be one of 'SOC2', 'ISO27001', or 'BOTH'"
        )

    release_id = _require_non_empty_str(
        payload.get("release_id"), "release_id"
    )

    raw_changes = payload.get("changes")
    if not isinstance(raw_changes, list) or len(raw_changes) == 0:
        raise ValueError("changes must be a non-empty list of dicts")
    changes = tuple(
        _validate_change_record(entry, index)
        for index, entry in enumerate(raw_changes)
    )

    return ChangeEvidenceInput(
        schema_version=schema_version,
        audit_framework=audit_framework,
        release_id=release_id,
        changes=changes,
    )
