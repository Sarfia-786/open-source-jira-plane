"""Validation schemas for R40-F42 Duplicate Issue Clusterer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F42"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40." "duplicate_near_collision_issue_clusterer.v1"
DEFAULT_SIMILARITY_THRESHOLD = 0.72


@dataclass(frozen=True)
class IssueRecord:
    """Normalized issue record with optional vector embedding."""

    issue_id: str
    title: str
    body: str
    embedding: tuple[float, ...] | None


@dataclass(frozen=True)
class DupeClustererRequest:
    """Validated request payload for duplicate issue clustering."""

    schema_version: str
    source_issue: IssueRecord
    candidates: tuple[IssueRecord, ...]
    similarity_threshold: float
    auto_merge: bool


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _parse_embedding(raw: Any, field_name: str) -> tuple[float, ...] | None:
    if raw is None:
        return None
    if not isinstance(raw, (list, tuple)) or len(raw) == 0:
        raise ValueError(f"{field_name} must be a non-empty list of numbers")
    values: list[float] = []
    for idx, entry in enumerate(raw):
        if isinstance(entry, bool) or not isinstance(entry, (int, float)):
            raise ValueError(f"{field_name}[{idx}] must be a numeric value")
        values.append(float(entry))
    return tuple(values)


def _parse_issue(raw: Any, field_name: str) -> IssueRecord:
    if not isinstance(raw, Mapping):
        raise ValueError(f"{field_name} must be a mapping")
    issue_id = _require_non_empty_str(raw.get("id"), f"{field_name}.id")
    title = _require_non_empty_str(raw.get("title"), f"{field_name}.title")
    body_raw = raw.get("body", "")
    if not isinstance(body_raw, str):
        raise ValueError(f"{field_name}.body must be a string")
    embedding = _parse_embedding(
        raw.get("embedding"), f"{field_name}.embedding"
    )
    return IssueRecord(
        issue_id=issue_id,
        title=title,
        body=body_raw,
        embedding=embedding,
    )


def _parse_threshold(raw: Any) -> float:
    if raw is None:
        return DEFAULT_SIMILARITY_THRESHOLD
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("similarity_threshold must be a number")
    threshold = float(raw)
    if threshold < 0.0 or threshold > 1.0:
        raise ValueError("similarity_threshold must be between 0.0 and 1.0")
    return threshold


def _parse_auto_merge(raw: Any) -> bool:
    if raw is None:
        return False
    if not isinstance(raw, bool):
        raise ValueError("auto_merge must be a boolean")
    if raw:
        raise ValueError(
            "auto_merge must be False; soft-link suggestions only"
        )
    return False


def validate_request(payload: Mapping[str, Any]) -> DupeClustererRequest:
    """Validate and normalize an R40-F42 request payload."""
    if not isinstance(payload, Mapping):
        raise ValueError("payload must be a mapping")
    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")
    source_issue = _parse_issue(payload.get("source_issue"), "source_issue")
    raw_candidates = payload.get("candidates")
    if not isinstance(raw_candidates, (list, tuple)):
        raise ValueError("candidates must be a list of issue mappings")
    candidates = tuple(
        _parse_issue(item, f"candidates[{idx}]")
        for idx, item in enumerate(raw_candidates)
    )
    similarity_threshold = _parse_threshold(
        payload.get("similarity_threshold")
    )
    auto_merge = _parse_auto_merge(payload.get("auto_merge"))
    return DupeClustererRequest(
        schema_version=schema_version,
        source_issue=source_issue,
        candidates=candidates,
        similarity_threshold=similarity_threshold,
        auto_merge=auto_merge,
    )
