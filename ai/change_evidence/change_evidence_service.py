"""Domain service for R40-F62 SOC2 / ISO-27001 change evidence exporter."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from ai.change_evidence.change_evidence_schema import (
    ChangeEvidenceResult,
    ChangeRecord,
    validate_change_evidence_payload,
)

FEATURE_ID = "R40-F62"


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


def _compute_merkle_root(leaf_hashes: list[str]) -> str:
    """Compute a binary SHA-256 Merkle root over a non-empty hash list."""
    level = list(leaf_hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            combined = f"{level[idx]}:{level[idx + 1]}".encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]


def _lint_change(change: ChangeRecord) -> list[dict[str, str]]:
    """Inspect a change record for missing audit evidence controls."""
    findings: list[dict[str, str]] = []
    if not change.pr_reviewed:
        findings.append(
            {
                "ticket_id": change.ticket_id,
                "pr_id": change.pr_id,
                "code": "MISSING_PR_REVIEW",
                "message": "Pull request has not been peer-reviewed",
            }
        )
    if not change.ci_passed:
        findings.append(
            {
                "ticket_id": change.ticket_id,
                "pr_id": change.pr_id,
                "code": "CI_NOT_PASSED",
                "message": "CI checks have not passed for this change",
            }
        )
    if not change.deploy_id:
        findings.append(
            {
                "ticket_id": change.ticket_id,
                "pr_id": change.pr_id,
                "code": "MISSING_DEPLOY_ID",
                "message": "Deployment identifier is empty",
            }
        )
    if not change.approver_id:
        findings.append(
            {
                "ticket_id": change.ticket_id,
                "pr_id": change.pr_id,
                "code": "MISSING_APPROVER_ID",
                "message": "Change approver identifier is empty",
            }
        )
    return findings


def execute_r40_f62(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate, lint, and package R40-F62 change-management evidence."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_change_evidence_payload(payload)

    pre_audit_lint_findings: list[dict[str, str]] = []
    compliant_changes = 0
    leaf_hashes: list[str] = []

    for change in request.changes:
        leaf_hashes.append(_compute_digest(change.to_dict()))
        findings = _lint_change(change)
        if not findings:
            compliant_changes += 1
        else:
            pre_audit_lint_findings.extend(findings)

    total_changes = len(request.changes)
    completeness_pct = round(compliant_changes / total_changes * 100.0, 2)
    audit_ready = len(pre_audit_lint_findings) == 0
    bundle_merkle_root = _compute_merkle_root(leaf_hashes)

    core: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_key,
        "audit_framework": request.audit_framework,
        "release_id": request.release_id,
        "total_changes": total_changes,
        "compliant_changes": compliant_changes,
        "completeness_pct": completeness_pct,
        "pre_audit_lint_findings": pre_audit_lint_findings,
        "audit_ready": audit_ready,
        "bundle_merkle_root": bundle_merkle_root,
    }
    digest_sha256 = _compute_digest(core)

    result = ChangeEvidenceResult(
        feature_id=FEATURE_ID,
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        audit_framework=request.audit_framework,
        release_id=request.release_id,
        total_changes=total_changes,
        compliant_changes=compliant_changes,
        completeness_pct=completeness_pct,
        pre_audit_lint_findings=pre_audit_lint_findings,
        audit_ready=audit_ready,
        bundle_merkle_root=bundle_merkle_root,
        digest_sha256=digest_sha256,
    )
    return result.to_dict()
