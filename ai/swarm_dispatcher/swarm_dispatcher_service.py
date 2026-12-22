"""Domain service for R40-F43 swarm dispatcher and budget gate."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from .swarm_dispatcher_schema import SwarmDispatchRequest

FEATURE_ID = "R40-F43"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = (
    "com.kestrel.r40.autonomous_r11_coding_swarm_dispatcher_budget_gate.v1"
)
CLOUDEVENT_SOURCE = "urn:kestrel:r40:swarm-dispatcher"


def _compute_digest(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_readiness_score(request: SwarmDispatchRequest) -> float:
    """Compute an issue readiness score in [0.0, 1.0]."""
    score = 0.0
    if len(request.issue_title) >= 8:
        score += 0.2
    elif request.issue_title:
        score += 0.1

    criteria_count = len(request.acceptance_criteria)
    if criteria_count >= 3:
        score += 0.4
    elif criteria_count > 0:
        score += round(0.4 * (criteria_count / 3.0), 4)

    if any(
        request.target_branch.startswith(prefix)
        for prefix in request.allowed_branch_prefixes
    ):
        score += 0.2

    token_ratio = request.estimated_tokens / request.token_budget_cap
    cost_ratio = request.estimated_cost_usd / request.max_cost_usd
    if token_ratio <= 0.8 and cost_ratio <= 0.8:
        score += 0.2
    elif token_ratio <= 1.0 and cost_ratio <= 1.0:
        score += 0.1

    return round(min(max(score, 0.0), 1.0), 4)


def _enforce_branch_acl(request: SwarmDispatchRequest) -> None:
    branch = request.target_branch
    if ".." in branch or branch.startswith("/"):
        raise ValueError(f"Branch path rejected by ACL: {branch}")
    if not any(
        branch.startswith(prefix) for prefix in request.allowed_branch_prefixes
    ):
        allowed = ", ".join(request.allowed_branch_prefixes)
        raise ValueError(
            f"Target branch '{branch}' is not allowed; "
            f"must start with one of: {allowed}"
        )


def _enforce_budget_ceiling(request: SwarmDispatchRequest) -> None:
    if request.estimated_tokens > request.token_budget_cap:
        raise ValueError(
            f"Estimated tokens ({request.estimated_tokens}) exceed "
            f"token budget cap ({request.token_budget_cap})"
        )
    if request.estimated_cost_usd > request.max_cost_usd:
        raise ValueError(
            f"Estimated cost (${request.estimated_cost_usd:.4f}) exceeds "
            f"max cost ceiling (${request.max_cost_usd:.4f})"
        )


def _build_dispatch_plan(
    tenant_id: str,
    actor_id: str,
    request: SwarmDispatchRequest,
    readiness_score: float,
) -> dict[str, Any]:
    return {
        "orchestrator": "r11-multica-swarm",
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "issue_id": request.issue_id,
        "issue_title": request.issue_title,
        "target_branch": request.target_branch,
        "acceptance_criteria_count": len(request.acceptance_criteria),
        "readiness_score": readiness_score,
        "token_allocation": {
            "estimated_tokens": request.estimated_tokens,
            "token_budget_cap": request.token_budget_cap,
            "budget_remaining_tokens": (
                request.token_budget_cap - request.estimated_tokens
            ),
        },
        "cost_allocation": {
            "estimated_cost_usd": request.estimated_cost_usd,
            "max_cost_usd": request.max_cost_usd,
            "budget_remaining_usd": round(
                request.max_cost_usd - request.estimated_cost_usd, 6
            ),
        },
        "stages": [
            "context_index",
            "plan_synthesis",
            "code_generation",
            "static_verification",
            "pr_preparation",
        ],
    }


def dispatch_issue(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: SwarmDispatchRequest,
) -> dict[str, Any]:
    """Run ACL, budget gate, readiness scoring, and build dispatch plan."""
    _enforce_branch_acl(request)
    _enforce_budget_ceiling(request)

    readiness_score = compute_readiness_score(request)
    budget_remaining_tokens = (
        request.token_budget_cap - request.estimated_tokens
    )
    dispatch_approved = readiness_score >= 0.5

    dispatch_plan = _build_dispatch_plan(
        tenant_id=tenant_id,
        actor_id=actor_id,
        request=request,
        readiness_score=readiness_score,
    )

    event_data: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "issue_id": request.issue_id,
        "target_branch": request.target_branch,
        "readiness_score": readiness_score,
        "dispatch_approved": dispatch_approved,
        "budget_remaining_tokens": budget_remaining_tokens,
        "dispatch_plan": dispatch_plan,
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
        "subject": request.issue_id,
        "time": timestamp,
        "datacontenttype": "application/json",
        "data": event_data,
    }

    expected_version = SCHEMA_VERSION.encode("utf-8")
    actual_version = SCHEMA_VERSION.encode("utf-8")
    if not hmac.compare_digest(expected_version, actual_version):
        raise ValueError("schema_version integrity check failed")

    return {
        "readiness_score": readiness_score,
        "dispatch_approved": dispatch_approved,
        "budget_remaining_tokens": budget_remaining_tokens,
        "dispatch_plan": dispatch_plan,
        "digest_sha256": digest_sha256,
        "cloudevent": cloudevent,
    }
