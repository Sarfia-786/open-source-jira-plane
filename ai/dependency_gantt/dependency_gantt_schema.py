"""Schema validation for dependency Gantt simulator (R40-F58)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_AUTO_COLLAPSE_THRESHOLD = 100


@dataclass(frozen=True)
class TaskNode:
    """Validated task entry for critical path calculation."""

    task_id: str
    duration_days: float


@dataclass(frozen=True)
class DependencyEdge:
    """Directed precedence edge from predecessor to successor."""

    source_id: str
    target_id: str


@dataclass(frozen=True)
class DependencyGanttRequest:
    """Validated input request for the R40-F58 simulator."""

    schema_version: str
    tasks: tuple[TaskNode, ...]
    edges: tuple[DependencyEdge, ...]
    auto_collapse_threshold: int = DEFAULT_AUTO_COLLAPSE_THRESHOLD


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def _require_duration(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"{field_name} must be a numeric value."
        raise ValueError(msg)
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        msg = f"{field_name} must be a finite number >= 0."
        raise ValueError(msg)
    return numeric


def validate_dependency_gantt_payload(
    payload: Mapping[str, Any],
) -> DependencyGanttRequest:
    """Validate and normalize an R40-F58 request payload."""
    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    raw_tasks = payload.get("tasks")
    if not isinstance(raw_tasks, list):
        msg = "tasks must be a list."
        raise ValueError(msg)

    tasks: list[TaskNode] = []
    seen_ids: set[str] = set()
    for index, raw_task in enumerate(raw_tasks):
        if not isinstance(raw_task, Mapping):
            msg = f"tasks[{index}] must be a mapping."
            raise ValueError(msg)
        task_id = _require_non_empty_str(
            raw_task.get("id"),
            f"tasks[{index}].id",
        )
        if task_id in seen_ids:
            msg = f"Duplicate task id '{task_id}'."
            raise ValueError(msg)
        seen_ids.add(task_id)
        duration = _require_duration(
            raw_task.get("duration_days"),
            f"tasks[{index}].duration_days",
        )
        tasks.append(TaskNode(task_id=task_id, duration_days=duration))

    raw_edges = payload.get("edges", [])
    if not isinstance(raw_edges, list):
        msg = "edges must be a list."
        raise ValueError(msg)

    edges: list[DependencyEdge] = []
    for index, raw_edge in enumerate(raw_edges):
        if not isinstance(raw_edge, Mapping):
            msg = f"edges[{index}] must be a mapping."
            raise ValueError(msg)
        source_id = _require_non_empty_str(
            raw_edge.get("from"),
            f"edges[{index}].from",
        )
        target_id = _require_non_empty_str(
            raw_edge.get("to"),
            f"edges[{index}].to",
        )
        if source_id not in seen_ids:
            msg = f"edges[{index}].from references unknown id '{source_id}'."
            raise ValueError(msg)
        if target_id not in seen_ids:
            msg = f"edges[{index}].to references unknown id '{target_id}'."
            raise ValueError(msg)
        edges.append(DependencyEdge(source_id=source_id, target_id=target_id))

    threshold = payload.get(
        "auto_collapse_threshold",
        DEFAULT_AUTO_COLLAPSE_THRESHOLD,
    )
    if isinstance(threshold, bool) or not isinstance(threshold, int):
        msg = "auto_collapse_threshold must be an integer."
        raise ValueError(msg)
    if threshold < 1:
        msg = "auto_collapse_threshold must be >= 1."
        raise ValueError(msg)

    return DependencyGanttRequest(
        schema_version=schema_version,
        tasks=tuple(tasks),
        edges=tuple(edges),
        auto_collapse_threshold=threshold,
    )
