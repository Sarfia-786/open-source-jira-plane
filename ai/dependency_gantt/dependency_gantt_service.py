"""Critical path method (CPM) service for R40-F58."""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from .dependency_gantt_schema import (
    SCHEMA_VERSION,
    DependencyGanttRequest,
    validate_dependency_gantt_payload,
)

FEATURE_ID = "R40-F58"
EVENT_TYPE = (
    "com.kestrel.r40."
    "interactive_dependency_gantt_critical_path_simulator.v1"
)
EVENT_SOURCE = "urn:kestrel:layer2:dependency_gantt"
FLOAT_TOLERANCE = 1e-9
SLA_LIMIT_MS = 500.0


def _sha256_hex(payload: Any) -> str:
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _topological_sort(
    request: DependencyGanttRequest,
) -> tuple[list[str], dict[str, list[str]], dict[str, list[str]]]:
    successors: dict[str, list[str]] = {
        task.task_id: [] for task in request.tasks
    }
    predecessors: dict[str, list[str]] = {
        task.task_id: [] for task in request.tasks
    }
    in_degree: dict[str, int] = {task.task_id: 0 for task in request.tasks}

    for edge in request.edges:
        successors[edge.source_id].append(edge.target_id)
        predecessors[edge.target_id].append(edge.source_id)
        in_degree[edge.target_id] += 1

    queue: deque[str] = deque(
        task.task_id for task in request.tasks if in_degree[task.task_id] == 0
    )
    topo_order: list[str] = []

    while queue:
        node = queue.popleft()
        topo_order.append(node)
        for nxt in successors[node]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(topo_order) != len(request.tasks):
        msg = "Dependency graph contains a cycle."
        raise ValueError(msg)

    return topo_order, predecessors, successors


def _compute_cpm(
    request: DependencyGanttRequest,
) -> tuple[float, list[str], list[dict[str, Any]]]:
    topo_order, predecessors, successors = _topological_sort(request)
    durations = {task.task_id: task.duration_days for task in request.tasks}

    earliest_start: dict[str, float] = {}
    earliest_finish: dict[str, float] = {}
    for tid in topo_order:
        es = max(
            (earliest_finish[pred] for pred in predecessors[tid]),
            default=0.0,
        )
        earliest_start[tid] = es
        earliest_finish[tid] = es + durations[tid]

    project_duration = max(
        (earliest_finish[tid] for tid in topo_order),
        default=0.0,
    )

    latest_start: dict[str, float] = {}
    latest_finish: dict[str, float] = {}
    total_float: dict[str, float] = {}
    for tid in reversed(topo_order):
        lf = min(
            (latest_start[succ] for succ in successors[tid]),
            default=project_duration,
        )
        ls = lf - durations[tid]
        slack = ls - earliest_start[tid]
        if abs(slack) <= FLOAT_TOLERANCE:
            slack = 0.0
        latest_finish[tid] = lf
        latest_start[tid] = ls
        total_float[tid] = round(slack, 9)

    critical_path_ids = [tid for tid in topo_order if total_float[tid] == 0.0]
    schedule = [
        {
            "id": tid,
            "duration_days": durations[tid],
            "earliest_start": round(earliest_start[tid], 9),
            "earliest_finish": round(earliest_finish[tid], 9),
            "latest_start": round(latest_start[tid], 9),
            "latest_finish": round(latest_finish[tid], 9),
            "total_float": total_float[tid],
        }
        for tid in topo_order
    ]
    return round(project_duration, 9), critical_path_ids, schedule


def simulate_dependency_gantt(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Run CPM simulation and return structured domain response."""
    started_at = time.perf_counter()
    request = validate_dependency_gantt_payload(payload)
    project_duration, critical_path_ids, schedule = _compute_cpm(request)
    auto_collapse_epics = bool(
        len(request.tasks) > request.auto_collapse_threshold
    )

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "project_duration_days": project_duration,
        "critical_path_ids": critical_path_ids,
        "auto_collapse_epics": auto_collapse_epics,
        "schedule": schedule,
    }
    digest_sha256 = _sha256_hex(digest_input)
    readonly_snapshot_id = f"snap_{digest_sha256[:16]}"
    event_time = datetime.now(timezone.utc).isoformat()

    event_data = {
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "project_duration_days": project_duration,
        "critical_path_ids": critical_path_ids,
        "auto_collapse_epics": auto_collapse_epics,
        "readonly_snapshot_id": readonly_snapshot_id,
        "digest_sha256": digest_sha256,
    }
    cloudevent = {
        "specversion": "1.0",
        "id": _sha256_hex(
            {
                "event_type": EVENT_TYPE,
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
            }
        )[:32],
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": readonly_snapshot_id,
        "time": event_time,
        "datacontenttype": "application/json",
        "data": event_data,
    }

    measured_latency_ms = round(
        (time.perf_counter() - started_at) * 1000.0,
        3,
    )
    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": measured_latency_ms <= SLA_LIMIT_MS,
        "measured_latency_ms": measured_latency_ms,
        "project_duration_days": project_duration,
        "critical_path_ids": critical_path_ids,
        "auto_collapse_epics": auto_collapse_epics,
        "readonly_snapshot_id": readonly_snapshot_id,
        "tasks": schedule,
    }
