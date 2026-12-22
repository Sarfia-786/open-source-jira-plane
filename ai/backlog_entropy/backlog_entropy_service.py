"""Domain service for R40-F47 backlog entropy scoring and soft-archive."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Any

from ai.backlog_entropy.backlog_entropy_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    BacklogEntropyRequest,
    BacklogIssue,
)


def _canonical_sha256(data: Any) -> str:
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _compute_entropy_score(
    issue: BacklogIssue,
    stale_threshold_days: int,
) -> float:
    decay_factor = 1.0 - math.exp(
        -issue.days_since_activity / max(float(stale_threshold_days), 1.0)
    )
    engagement_bonus = min(
        0.25,
        (issue.comment_count * 0.03) + (issue.linked_prs * 0.12),
    )
    raw_score = decay_factor - engagement_bonus
    bounded = max(0.0, min(1.0, raw_score))
    return round(bounded, 4)


def _classify_issue(
    issue: BacklogIssue,
    stale_threshold_days: int,
    snooze_warning_days: int,
) -> str:
    if issue.days_since_activity >= stale_threshold_days:
        return "soft_archive_candidate"
    warning_cutoff = max(0.0, stale_threshold_days - snooze_warning_days)
    if issue.days_since_activity >= warning_cutoff:
        return "snooze_warning"
    return "active"


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    event_data: dict[str, Any],
    digest_sha256: str,
) -> dict[str, Any]:
    event_id_seed = f"{FEATURE_ID}:{tenant_id}:{idempotency_key}"
    event_id = hashlib.sha256(event_id_seed.encode("utf-8")).hexdigest()[:32]
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:tenant:{tenant_id}:backlog-entropy",
        "type": EVENT_TYPE,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "subject": f"{tenant_id}/backlog",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "digestsha256": digest_sha256,
        "data": event_data,
    }


def score_backlog_entropy(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: BacklogEntropyRequest,
) -> dict[str, Any]:
    """Score backlog issues and classify reversible archive candidates."""
    scored_issues: list[dict[str, Any]] = []
    stale_candidate_count = 0
    snooze_warning_count = 0
    active_count = 0

    for issue in request.issues:
        entropy_score = _compute_entropy_score(
            issue=issue,
            stale_threshold_days=request.stale_threshold_days,
        )
        classification = _classify_issue(
            issue=issue,
            stale_threshold_days=request.stale_threshold_days,
            snooze_warning_days=request.snooze_warning_days,
        )
        if classification == "soft_archive_candidate":
            stale_candidate_count += 1
        elif classification == "snooze_warning":
            snooze_warning_count += 1
        else:
            active_count += 1

        scored_issues.append(
            {
                "id": issue.issue_id,
                "days_since_activity": issue.days_since_activity,
                "comment_count": issue.comment_count,
                "linked_prs": issue.linked_prs,
                "entropy_score": entropy_score,
                "classification": classification,
                "soft_archive_reversible": True,
            }
        )

    domain_output: dict[str, Any] = {
        "scored_count": len(scored_issues),
        "stale_candidate_count": stale_candidate_count,
        "snooze_warning_count": snooze_warning_count,
        "active_count": active_count,
        "stale_threshold_days": request.stale_threshold_days,
        "snooze_warning_days": request.snooze_warning_days,
        "soft_archive_reversible": True,
        "hard_delete": False,
        "scored_issues": scored_issues,
    }

    digest_payload = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "domain_output": domain_output,
    }
    digest_sha256 = _canonical_sha256(digest_payload)

    cloudevent = _build_cloudevent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        event_data=domain_output,
        digest_sha256=digest_sha256,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        **domain_output,
    }
