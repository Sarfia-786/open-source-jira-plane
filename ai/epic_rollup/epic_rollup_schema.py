"""Schema validation for R40-F56 multi-repo epic rollup requests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True)
class RepoStatus:
    """Authorized issue counts for a single repository."""

    repo_name: str
    completed_issues: int
    total_issues: int
    authorized: bool


@dataclass(frozen=True)
class EpicRollupRequest:
    """Validated request payload for R40-F56 epic rollup."""

    epic_id: str
    repos: tuple[RepoStatus, ...]
    webhook_lag_minutes: float
    schema_version: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_non_negative_int(value: Any, field_name: str) -> int:
    """Validate that a field is a non-negative integer (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < 0:
        raise ValueError(f"{field_name} must be >= 0")
    return value


def _validate_repo(raw_repo: Any, index: int) -> RepoStatus:
    """Validate a single repository entry from the payload."""
    if not isinstance(raw_repo, dict):
        raise ValueError(f"repos[{index}] must be a dict")
    repo_name = _require_non_empty_str(
        raw_repo.get("repo_name"), f"repos[{index}].repo_name"
    )
    completed = _require_non_negative_int(
        raw_repo.get("completed_issues"),
        f"repos[{index}].completed_issues",
    )
    total = _require_non_negative_int(
        raw_repo.get("total_issues"), f"repos[{index}].total_issues"
    )
    authorized = raw_repo.get("authorized")
    if not isinstance(authorized, bool):
        raise ValueError(f"repos[{index}].authorized must be a bool")
    return RepoStatus(
        repo_name=repo_name,
        completed_issues=completed,
        total_issues=total,
        authorized=authorized,
    )


def validate_epic_rollup_payload(
    payload: dict[str, Any],
) -> EpicRollupRequest:
    """Validate raw R40-F56 payload and return EpicRollupRequest."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    epic_id = _require_non_empty_str(payload.get("epic_id"), "epic_id")

    raw_repos = payload.get("repos")
    if not isinstance(raw_repos, list):
        raise ValueError("repos must be a list")

    repos = tuple(
        _validate_repo(entry, idx) for idx, entry in enumerate(raw_repos)
    )

    raw_lag = payload.get("webhook_lag_minutes", 0.0)
    if isinstance(raw_lag, bool) or not isinstance(raw_lag, (int, float)):
        raise ValueError("webhook_lag_minutes must be a float >= 0")
    webhook_lag_minutes = float(raw_lag)
    if webhook_lag_minutes < 0.0:
        raise ValueError("webhook_lag_minutes must be >= 0")

    return EpicRollupRequest(
        epic_id=epic_id,
        repos=repos,
        webhook_lag_minutes=webhook_lag_minutes,
        schema_version=schema_version,
    )
