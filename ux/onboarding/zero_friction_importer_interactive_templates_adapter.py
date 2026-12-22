"""Importer normalization and template hydration adapter for R40-F19."""

from __future__ import annotations

import hashlib
from typing import Any

from .zero_friction_importer_interactive_templates_schema import ImportItem

STEP_ORDER: tuple[str, ...] = (
    "connect",
    "map_fields",
    "preview",
    "import",
    "completed",
)

_STATUS_MAPS: dict[str, dict[str, str]] = {
    "jira": {
        "to do": "unstarted",
        "backlog": "backlog",
        "in progress": "started",
        "in review": "started",
        "done": "completed",
        "closed": "completed",
    },
    "linear": {
        "triage": "backlog",
        "backlog": "backlog",
        "todo": "unstarted",
        "in progress": "started",
        "done": "completed",
        "canceled": "cancelled",
    },
    "csv": {
        "open": "unstarted",
        "new": "backlog",
        "active": "started",
        "resolved": "completed",
        "closed": "completed",
    },
    "trello": {
        "to do": "unstarted",
        "ideas": "backlog",
        "doing": "started",
        "done": "completed",
        "archived": "cancelled",
    },
}

_PRIORITY_MAP: dict[str, str] = {
    "highest": "urgent",
    "critical": "urgent",
    "urgent": "urgent",
    "high": "high",
    "medium": "medium",
    "normal": "medium",
    "low": "low",
    "lowest": "low",
    "none": "none",
}

_TEMPLATES: dict[str, dict[str, Any]] = {
    "agile_sprint": {
        "states": ["backlog", "unstarted", "started", "completed"],
        "default_views": ["active_sprint_board", "backlog_list", "burndown"],
        "sample_automations": [
            "auto_assign_on_start",
            "carry_over_incomplete_sprint_items",
        ],
    },
    "kanban_flow": {
        "states": ["backlog", "ready", "in_progress", "review", "done"],
        "default_views": ["kanban_board", "wip_limit_summary"],
        "sample_automations": [
            "flag_wip_limit_exceeded",
            "notify_stale_in_progress",
        ],
    },
    "bug_triage": {
        "states": ["triage", "confirmed", "fixing", "verified", "closed"],
        "default_views": ["triage_inbox", "severity_matrix"],
        "sample_automations": [
            "escalate_urgent_bugs",
            "auto_label_regression",
        ],
    },
    "product_roadmap": {
        "states": ["discovery", "planned", "in_delivery", "shipped"],
        "default_views": ["timeline_gantt", "quarterly_initiatives"],
        "sample_automations": [
            "rollup_epic_progress",
            "digest_weekly_milestones",
        ],
    },
}


def build_state_machine(current_step: str) -> dict[str, Any]:
    """Compute progressive-disclosure onboarding state machine snapshot."""
    step_index = STEP_ORDER.index(current_step)
    next_step = (
        STEP_ORDER[step_index + 1]
        if step_index + 1 < len(STEP_ORDER)
        else None
    )
    progress_percent = int(round((step_index + 1) / len(STEP_ORDER) * 100))
    return {
        "current_step": current_step,
        "step_index": step_index,
        "next_step": next_step,
        "progress_percent": progress_percent,
        "unlocked_steps": list(STEP_ORDER[: step_index + 1]),
    }


def _compute_dedup_key(
    tenant_id: str, source_platform: str, external_id: str
) -> str:
    raw = f"{tenant_id}:{source_platform}:{external_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def normalize_items(
    *,
    tenant_id: str,
    source_platform: str,
    items: tuple[ImportItem, ...],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Normalize source items into Plane mappings and detect duplicates."""
    status_map = _STATUS_MAPS[source_platform]
    seen_ids: set[str] = set()
    mapped: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for item in items:
        dedup_key = _compute_dedup_key(
            tenant_id, source_platform, item.external_id
        )
        if item.external_id in seen_ids:
            conflicts.append(
                {
                    "external_id": item.external_id,
                    "dedup_key": dedup_key,
                    "reason": "duplicate_external_id",
                }
            )
            continue
        seen_ids.add(item.external_id)

        raw_status = (item.status or "").lower()
        normalized_status = status_map.get(raw_status, "backlog")
        raw_priority = (item.priority or "").lower()
        normalized_priority = _PRIORITY_MAP.get(raw_priority, "medium")

        mapped.append(
            {
                "external_id": item.external_id,
                "title": item.title,
                "status": normalized_status,
                "priority": normalized_priority,
                "source_platform": source_platform,
                "dedup_key": dedup_key,
            }
        )

    return mapped, conflicts


def hydrate_template(
    template_id: str, *, static_only: bool = False
) -> dict[str, Any]:
    """Hydrate interactive starter template metadata."""
    spec = _TEMPLATES[template_id]
    return {
        "template_id": template_id,
        "states": list(spec["states"]),
        "default_views": list(spec["default_views"]),
        "sample_automations": list(spec["sample_automations"]),
        "hydration_mode": (
            "static_builtin" if static_only else "interactive_live"
        ),
    }
