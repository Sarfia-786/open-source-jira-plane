"""Schema definitions and validation for R40-F44 scope creep detector."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_LOC_ALERT_THRESHOLD = 400
DEFAULT_FILE_ALERT_THRESHOLD = 15


def _require_positive_int(
    data: dict[str, Any],
    key: str,
    *,
    default: int | None = None,
) -> int:
    if key not in data or data[key] is None:
        if default is not None:
            return default
        raise ValueError(f"{key} must be a positive integer")
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{key} must be a positive integer")
    return value


def _require_non_negative_int(data: dict[str, Any], key: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{key} must be a non-negative integer")
    return value


def _require_str_list(data: dict[str, Any], key: str) -> list[str]:
    raw = data.get(key)
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"{key} must be a list of strings")
    result: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{key} entries must be non-empty strings")
        result.append(item.strip())
    return result


@dataclass(frozen=True)
class ChangedFile:
    """Validated file diff entry."""

    path: str
    additions: int
    deletions: int

    @classmethod
    def from_dict(cls, entry: dict[str, Any]) -> ChangedFile:
        """Validate and construct a ChangedFile from a dictionary."""
        if not isinstance(entry, dict):
            raise ValueError("changed_files entries must be dictionaries")
        path = entry.get("path")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("changed_files[].path must be a non-empty string")
        additions = _require_non_negative_int(entry, "additions")
        deletions = _require_non_negative_int(entry, "deletions")
        return cls(
            path=path.strip(),
            additions=additions,
            deletions=deletions,
        )


@dataclass(frozen=True)
class ScopeCreepRequest:
    """Validated input for R40-F44 PR-to-issue scope creep detection."""

    pr_number: int
    linked_issue_ids: tuple[str, ...]
    expected_paths: tuple[str, ...]
    changed_files: tuple[ChangedFile, ...]
    loc_alert_threshold: int = DEFAULT_LOC_ALERT_THRESHOLD
    file_alert_threshold: int = DEFAULT_FILE_ALERT_THRESHOLD

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> ScopeCreepRequest:
        """Validate and construct a ScopeCreepRequest from a dictionary."""
        if not isinstance(payload, dict):
            raise ValueError("payload must be a dictionary")

        pr_number = _require_positive_int(payload, "pr_number")
        linked_issue_ids = _require_str_list(payload, "linked_issue_ids")
        expected_paths = _require_str_list(payload, "expected_paths")

        raw_files = payload.get("changed_files")
        if not isinstance(raw_files, list):
            raise ValueError("changed_files must be a list of file objects")
        changed_files = [ChangedFile.from_dict(item) for item in raw_files]

        loc_alert_threshold = _require_positive_int(
            payload,
            "loc_alert_threshold",
            default=DEFAULT_LOC_ALERT_THRESHOLD,
        )
        file_alert_threshold = _require_positive_int(
            payload,
            "file_alert_threshold",
            default=DEFAULT_FILE_ALERT_THRESHOLD,
        )

        return cls(
            pr_number=pr_number,
            linked_issue_ids=tuple(linked_issue_ids),
            expected_paths=tuple(expected_paths),
            changed_files=tuple(changed_files),
            loc_alert_threshold=loc_alert_threshold,
            file_alert_threshold=file_alert_threshold,
        )
