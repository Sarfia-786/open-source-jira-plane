"""Domain schema and validation for R40-F47 backlog entropy scorer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F47"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.backlog_entropy_scorer_auto_stale_archiver.v1"
MIN_THRESHOLD_DAYS = 14
DEFAULT_STALE_THRESHOLD_DAYS = 60
DEFAULT_SNOOZE_WARNING_DAYS = 14


@dataclass(frozen=True)
class BacklogIssue:
    """Validated issue metrics for entropy scoring."""

    issue_id: str
    days_since_activity: float
    comment_count: int
    linked_prs: int


@dataclass(frozen=True)
class BacklogEntropyRequest:
    """Validated input contract for R40-F47 backlog entropy scoring."""

    issues: tuple[BacklogIssue, ...]
    stale_threshold_days: int
    snooze_warning_days: int
    hard_delete: bool
    schema_version: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")
    return value


def _require_min_days(value: Any, field_name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    return value


def _parse_issue(raw: Any, index: int) -> BacklogIssue:
    if not isinstance(raw, dict):
        raise ValueError(f"issues[{index}] must be a dict")

    issue_id = _require_non_empty_str(raw.get("id"), f"issues[{index}].id")

    days = raw.get("days_since_activity")
    if (
        isinstance(days, bool)
        or not isinstance(days, (int, float))
        or days < 0
    ):
        msg = f"issues[{index}].days_since_activity must be >= 0"
        raise ValueError(msg)

    comment_count = _require_non_negative_int(
        raw.get("comment_count"),
        f"issues[{index}].comment_count",
    )
    linked_prs = _require_non_negative_int(
        raw.get("linked_prs"),
        f"issues[{index}].linked_prs",
    )

    return BacklogIssue(
        issue_id=issue_id,
        days_since_activity=float(days),
        comment_count=comment_count,
        linked_prs=linked_prs,
    )


def validate_backlog_entropy_payload(payload: Any) -> BacklogEntropyRequest:
    """Validate and normalize an R40-F47 payload dict."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    stale_threshold = _require_min_days(
        payload.get("stale_threshold_days", DEFAULT_STALE_THRESHOLD_DAYS),
        "stale_threshold_days",
        MIN_THRESHOLD_DAYS,
    )
    snooze_warning = _require_min_days(
        payload.get("snooze_warning_days", DEFAULT_SNOOZE_WARNING_DAYS),
        "snooze_warning_days",
        MIN_THRESHOLD_DAYS,
    )

    hard_delete = payload.get("hard_delete", False)
    if not isinstance(hard_delete, bool):
        raise ValueError("hard_delete must be a boolean")
    if hard_delete:
        raise ValueError("hard_delete must be False; soft-archive only")

    raw_issues = payload.get("issues")
    if not isinstance(raw_issues, list):
        raise ValueError("issues must be a list")

    issues = tuple(
        _parse_issue(raw_issue, idx)
        for idx, raw_issue in enumerate(raw_issues)
    )

    return BacklogEntropyRequest(
        issues=issues,
        stale_threshold_days=stale_threshold,
        snooze_warning_days=snooze_warning,
        hard_delete=False,
        schema_version=schema_version,
    )
