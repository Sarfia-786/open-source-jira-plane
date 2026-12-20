"""Schema validation for R40-F45 regression lineage payloads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True, slots=True)
class SuspectCommit:
    """Normalized suspect commit entry for frame/file overlap ranking."""

    sha: str
    pr_number: int
    files: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LineageEdge:
    """Directed edge in an issue-commit-error lineage graph."""

    source: str
    target: str


@dataclass(frozen=True, slots=True)
class RegressionLineageRequest:
    """Validated input model for R40-F45 regression lineage analysis."""

    stacktrace: str
    suspect_commits: tuple[SuspectCommit, ...]
    lineage_edges: tuple[LineageEdge, ...]
    sourcemap_release: str | None
    schema_version: str


def _validate_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _parse_suspect_commits(raw_commits: Any) -> tuple[SuspectCommit, ...]:
    if not isinstance(raw_commits, list):
        raise ValueError("suspect_commits must be a list.")

    parsed: list[SuspectCommit] = []
    for index, item in enumerate(raw_commits):
        if not isinstance(item, dict):
            raise ValueError(f"suspect_commits[{index}] must be a dict.")

        sha = _validate_non_empty_str(
            item.get("sha"),
            f"suspect_commits[{index}].sha",
        )
        pr_number = item.get("pr_number")
        if isinstance(pr_number, bool) or not isinstance(pr_number, int):
            raise ValueError(
                f"suspect_commits[{index}].pr_number must be an integer."
            )

        raw_files = item.get("files")
        if not isinstance(raw_files, list):
            raise ValueError(f"suspect_commits[{index}].files must be a list.")
        files = tuple(
            _validate_non_empty_str(
                file_path,
                f"suspect_commits[{index}].files[{file_idx}]",
            )
            for file_idx, file_path in enumerate(raw_files)
        )
        parsed.append(SuspectCommit(sha=sha, pr_number=pr_number, files=files))
    return tuple(parsed)


def _parse_lineage_edges(raw_edges: Any) -> tuple[LineageEdge, ...]:
    if not isinstance(raw_edges, list):
        raise ValueError("lineage_edges must be a list.")

    parsed: list[LineageEdge] = []
    for index, item in enumerate(raw_edges):
        if not isinstance(item, dict):
            raise ValueError(f"lineage_edges[{index}] must be a dict.")

        source = _validate_non_empty_str(
            item.get("from"),
            f"lineage_edges[{index}].from",
        )
        target = _validate_non_empty_str(
            item.get("to"),
            f"lineage_edges[{index}].to",
        )
        parsed.append(LineageEdge(source=source, target=target))
    return tuple(parsed)


def _parse_sourcemap_release(raw_release: Any) -> str | None:
    if raw_release is None:
        return None
    return _validate_non_empty_str(raw_release, "sourcemap_release")


def validate_regression_lineage_payload(
    payload: dict[str, Any],
) -> RegressionLineageRequest:
    """Validate an incoming R40-F45 payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary.")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'.")

    stacktrace = _validate_non_empty_str(
        payload.get("stacktrace"),
        "stacktrace",
    )
    suspect_commits = _parse_suspect_commits(payload.get("suspect_commits"))
    lineage_edges = _parse_lineage_edges(payload.get("lineage_edges"))
    sourcemap_release = _parse_sourcemap_release(
        payload.get("sourcemap_release")
    )

    return RegressionLineageRequest(
        stacktrace=stacktrace,
        suspect_commits=suspect_commits,
        lineage_edges=lineage_edges,
        sourcemap_release=sourcemap_release,
        schema_version=schema_version,
    )


__all__ = [
    "SCHEMA_VERSION",
    "LineageEdge",
    "RegressionLineageRequest",
    "SuspectCommit",
    "validate_regression_lineage_payload",
]
