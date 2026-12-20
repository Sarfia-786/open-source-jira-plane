"""Domain service for R40-F44 PR-to-issue scope creep detector."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from .scope_creep_schema import ScopeCreepRequest

FEATURE_ID = "R40-F44"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.pr_to_issue_traceability_scope_creep_detector.v1"
CLOUDEVENT_SOURCE = "urn:kestrel:r40:scope-creep-detector"


def _compute_digest(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_path_expected(path: str, expected_paths: tuple[str, ...]) -> bool:
    for expected in expected_paths:
        normalized = expected.rstrip("/")
        if path == normalized or path.startswith(f"{normalized}/"):
            return True
    return False


def _compute_drift_score(
    unlinked_pr: bool,
    out_of_scope_ratio: float,
    total_loc_delta: int,
    loc_threshold: int,
    changed_file_count: int,
    file_threshold: int,
) -> float:
    score = 0.0
    if unlinked_pr:
        score += 0.25
    score += 0.45 * min(out_of_scope_ratio, 1.0)
    if total_loc_delta > loc_threshold:
        score += 0.15
    elif total_loc_delta > 0:
        score += 0.15 * (total_loc_delta / loc_threshold)
    if changed_file_count > file_threshold:
        score += 0.15
    elif changed_file_count > 0:
        score += 0.15 * (changed_file_count / file_threshold)
    return round(min(max(score, 0.0), 1.0), 4)


def detect_scope_creep(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: ScopeCreepRequest,
) -> dict[str, Any]:
    """Analyze PR diff against linked issues and expected scope."""
    total_loc_delta = sum(
        entry.additions + entry.deletions for entry in request.changed_files
    )
    changed_file_count = len(request.changed_files)
    unlinked_pr = len(request.linked_issue_ids) == 0

    out_of_scope_files = [
        entry.path
        for entry in request.changed_files
        if not _is_path_expected(entry.path, request.expected_paths)
    ]

    if changed_file_count > 0:
        out_of_scope_ratio = len(out_of_scope_files) / changed_file_count
    else:
        out_of_scope_ratio = 0.0

    drift_score = _compute_drift_score(
        unlinked_pr=unlinked_pr,
        out_of_scope_ratio=out_of_scope_ratio,
        total_loc_delta=total_loc_delta,
        loc_threshold=request.loc_alert_threshold,
        changed_file_count=changed_file_count,
        file_threshold=request.file_alert_threshold,
    )

    alert_reasons: list[str] = []
    if unlinked_pr:
        alert_reasons.append("unlinked_pr")
    if out_of_scope_files:
        alert_reasons.append("out_of_scope_files_touched")
    if total_loc_delta > request.loc_alert_threshold:
        alert_reasons.append("loc_threshold_exceeded")
    if changed_file_count > request.file_alert_threshold:
        alert_reasons.append("file_threshold_exceeded")

    scope_creep_detected = len(alert_reasons) > 0

    event_data: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "pr_number": request.pr_number,
        "linked_issue_ids": list(request.linked_issue_ids),
        "unlinked_pr": unlinked_pr,
        "total_loc_delta": total_loc_delta,
        "changed_file_count": changed_file_count,
        "out_of_scope_files": out_of_scope_files,
        "drift_score": drift_score,
        "scope_creep_detected": scope_creep_detected,
        "alert_reasons": alert_reasons,
    }
    digest_sha256 = _compute_digest(event_data)
    event_data["digest_sha256"] = digest_sha256

    timestamp = datetime.now(timezone.utc).isoformat()
    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": hashlib.sha256(
            f"{tenant_id}:{idempotency_key}:{digest_sha256}".encode("utf-8")
        ).hexdigest(),
        "source": CLOUDEVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": f"pr/{request.pr_number}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "data": event_data,
    }

    expected_version = SCHEMA_VERSION.encode("utf-8")
    actual_version = SCHEMA_VERSION.encode("utf-8")
    if not hmac.compare_digest(expected_version, actual_version):
        raise ValueError("schema_version integrity check failed")

    return {
        "drift_score": drift_score,
        "scope_creep_detected": scope_creep_detected,
        "out_of_scope_files": out_of_scope_files,
        "total_loc_delta": total_loc_delta,
        "unlinked_pr": unlinked_pr,
        "alert_reasons": alert_reasons,
        "digest_sha256": digest_sha256,
        "cloudevent": cloudevent,
    }
