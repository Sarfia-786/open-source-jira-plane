"""Core decomposition service for R40-F41."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from ai.spec_decomposer.spec_decomposer_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    DependencyEdge,
    SpecDecomposerRequest,
)

SLA_THRESHOLD_MS = 5000.0
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
_BULLET_RE = re.compile(r"^[-*+]\s+(.*)$")


def _compute_sha256(data: Any) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(canonical).hexdigest()


def _split_spec_sections(
    spec_title: str, spec_body: str, max_epics: int
) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    current_title: str | None = None
    current_items: list[str] = []

    for raw_line in spec_body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        heading_match = _HEADING_RE.match(line)
        if heading_match:
            if current_title is not None:
                sections.append((current_title, current_items))
            current_title = heading_match.group(1).strip()
            current_items = []
            continue
        bullet_match = _BULLET_RE.match(line)
        item_text = bullet_match.group(1).strip() if bullet_match else line
        if current_title is None:
            current_title = f"{spec_title} Core"
        current_items.append(item_text)

    if current_title is not None:
        sections.append((current_title, current_items))

    if not sections:
        sections.append((spec_title, [spec_body]))

    if len(sections) <= max_epics:
        return sections

    trimmed = sections[:max_epics]
    overflow_items: list[str] = []
    for title, items in sections[max_epics:]:
        overflow_items.append(title)
        overflow_items.extend(items)
    last_title, last_items = trimmed[-1]
    trimmed[-1] = (last_title, last_items + overflow_items)
    return trimmed


def _build_acceptance_criteria(
    epic_title: str, issue_title: str
) -> dict[str, str]:
    return {
        "given": f"the system has context for '{epic_title}'",
        "when": f"'{issue_title}' is executed",
        "then": f"'{issue_title}' completes and passes verification",
    }


def _topological_sort(
    node_ids: list[str], dependencies: tuple[DependencyEdge, ...]
) -> list[str]:
    ordered_nodes: list[str] = []
    seen: set[str] = set()
    for node_id in node_ids:
        if node_id not in seen:
            ordered_nodes.append(node_id)
            seen.add(node_id)
    for edge in dependencies:
        for endpoint in (edge.source, edge.target):
            if endpoint not in seen:
                ordered_nodes.append(endpoint)
                seen.add(endpoint)

    adjacency: dict[str, list[str]] = {n: [] for n in ordered_nodes}
    indegree: dict[str, int] = {n: 0 for n in ordered_nodes}
    for edge in dependencies:
        adjacency[edge.source].append(edge.target)
        indegree[edge.target] += 1

    queue: deque[str] = deque(n for n in ordered_nodes if indegree[n] == 0)
    topo_order: list[str] = []
    while queue:
        current = queue.popleft()
        topo_order.append(current)
        for neighbor in adjacency[current]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)

    if len(topo_order) != len(ordered_nodes):
        raise ValueError("dependency graph contains a cycle")
    return topo_order


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    digest_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    event_id = _compute_sha256(
        {
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
            "event_type": EVENT_TYPE,
        }
    )
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:{tenant_id}:r40-f41",
        "type": EVENT_TYPE,
        "subject": FEATURE_ID,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "digestsha256": digest_sha256,
        "data": data,
    }


def decompose_spec(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: SpecDecomposerRequest,
) -> dict[str, Any]:
    """Decompose a specification into epics, issues, and criteria."""
    start_time = time.perf_counter()
    sections = _split_spec_sections(
        request.spec_title, request.spec_body, request.max_epics
    )

    epics: list[dict[str, Any]] = []
    epic_ids: list[str] = []
    issue_count = 0

    for epic_idx, (epic_title, items) in enumerate(sections, start=1):
        epic_id = f"EPIC-{epic_idx:02d}"
        epic_ids.append(epic_id)
        issue_texts = items if items else [f"Implement {epic_title}"]
        issues: list[dict[str, Any]] = []
        for issue_idx, issue_text in enumerate(issue_texts, start=1):
            issue_id = f"{epic_id}-ISS-{issue_idx:02d}"
            issues.append(
                {
                    "id": issue_id,
                    "title": issue_text,
                    "acceptance_criteria": _build_acceptance_criteria(
                        epic_title, issue_text
                    ),
                }
            )
            issue_count += 1
        epics.append(
            {
                "id": epic_id,
                "title": epic_title,
                "issues": issues,
            }
        )

    topological_order = _topological_sort(epic_ids, request.dependencies)
    epic_count = len(epics)

    domain_payload: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "spec_title": request.spec_title,
        "epic_count": epic_count,
        "issue_count": issue_count,
        "epics": epics,
        "topological_order": topological_order,
    }
    digest_sha256 = _compute_sha256(domain_payload)
    cloudevent = _build_cloudevent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        digest_sha256=digest_sha256,
        data=domain_payload,
    )

    measured_latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": measured_latency_ms <= SLA_THRESHOLD_MS,
        "measured_latency_ms": measured_latency_ms,
        "epic_count": epic_count,
        "issue_count": issue_count,
        "epics": epics,
        "topological_order": topological_order,
    }
