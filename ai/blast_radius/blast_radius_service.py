"""Tarjan SCC and blast radius analysis service for R40-F49."""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from ai.blast_radius.blast_radius_schema import (
    SCHEMA_VERSION,
    BlastRadiusRequest,
    DependencyNode,
)

FEATURE_ID = "R40-F49"
EVENT_TYPE = "com.kestrel.r40.cross_team_dependency_blocker_blast_radius.v1"
BLAST_RADIUS_SLA_MS = 200
EVENT_SOURCE = "urn:kestrel:ai:blast_radius"


def _tarjan_sccs(
    node_ids: list[str],
    adj: dict[str, list[str]],
) -> list[list[str]]:
    """Compute strongly connected components using Tarjan's algorithm."""
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    sccs: list[list[str]] = []

    def strongconnect(node: str) -> None:
        nonlocal index_counter
        indices[node] = index_counter
        lowlink[node] = index_counter
        index_counter += 1
        stack.append(node)
        on_stack.add(node)

        for neighbor in adj.get(node, []):
            if neighbor not in indices:
                strongconnect(neighbor)
                lowlink[node] = min(lowlink[node], lowlink[neighbor])
            elif neighbor in on_stack:
                lowlink[node] = min(lowlink[node], indices[neighbor])

        if lowlink[node] == indices[node]:
            component: list[str] = []
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.append(member)
                if member == node:
                    break
            sccs.append(sorted(component))

    for node in sorted(node_ids):
        if node not in indices:
            strongconnect(node)

    return sorted(sccs)


def _break_cyclic_edges(
    adj: dict[str, list[str]],
    cyclic_sccs: list[list[str]],
) -> dict[str, list[str]]:
    """Return DAG adjacency dict by breaking back-edges inside cyclic SCCs."""
    scc_lookup: dict[str, int] = {}
    for idx, comp in enumerate(cyclic_sccs):
        for member in comp:
            scc_lookup[member] = idx

    dag: dict[str, list[str]] = {}
    for source, targets in adj.items():
        src_scc = scc_lookup.get(source)
        kept: list[str] = []
        for target in targets:
            tgt_scc = scc_lookup.get(target)
            if source == target:
                continue
            if src_scc is not None and src_scc == tgt_scc:
                if source < target:
                    kept.append(target)
                continue
            kept.append(target)
        dag[source] = kept
    return dag


def _downstream_bfs(
    blocker_id: str,
    adj: dict[str, list[str]],
) -> tuple[list[str], int]:
    """Compute sorted downstream impacted nodes and max path depth."""
    if blocker_id not in adj:
        return [], 0

    visited: set[str] = {blocker_id}
    depth_map: dict[str, int] = {blocker_id: 0}
    queue: deque[str] = deque([blocker_id])

    while queue:
        current = queue.popleft()
        cur_depth = depth_map[current]
        for neighbor in adj.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                depth_map[neighbor] = cur_depth + 1
                queue.append(neighbor)

    impacted = sorted(visited - {blocker_id})
    max_depth = max((depth_map[n] for n in impacted), default=0)
    return impacted, max_depth


def _compute_risk_score(
    impacted_count: int,
    total_allowed: int,
    impacted_teams_count: int,
    max_depth: int,
    cycle_count: int,
) -> float:
    """Compute normalized critical-path risk score in [0.0, 1.0]."""
    if impacted_count == 0 or total_allowed == 0:
        return 0.0
    spread = impacted_count / max(total_allowed - 1, 1)
    depth_factor = min(max_depth / 5.0, 1.0)
    team_factor = min(impacted_teams_count / 4.0, 1.0)
    cycle_penalty = min(cycle_count * 0.1, 0.2)
    raw = (
        0.45 * spread
        + 0.25 * depth_factor
        + 0.20 * team_factor
        + cycle_penalty
    )
    return round(min(max(raw, 0.0), 1.0), 4)


def _sha256_json(data: Any) -> str:
    """Compute canonical SHA-256 hex digest of JSON-serializable data."""
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_blast_radius(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: BlastRadiusRequest,
) -> dict[str, Any]:
    """Run ACL-filtered Tarjan SCC and transitive blast radius analysis."""
    start = time.perf_counter()
    allowed_ws = set(request.allowed_workspaces)
    node_map: dict[str, DependencyNode] = {
        node.id: node
        for node in request.nodes
        if node.workspace_id in allowed_ws
    }
    node_ids = sorted(node_map.keys())
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    seen_edges: set[tuple[str, str]] = set()
    for edge in request.edges:
        if edge.source in node_map and edge.target in node_map:
            pair = (edge.source, edge.target)
            if pair not in seen_edges:
                seen_edges.add(pair)
                adj[edge.source].append(edge.target)
    for nid in node_ids:
        adj[nid].sort()

    sccs = _tarjan_sccs(node_ids, adj)
    cyclic_sccs = [
        comp
        for comp in sccs
        if len(comp) > 1 or (len(comp) == 1 and comp[0] in adj[comp[0]])
    ]
    cycle_count = len(cyclic_sccs)
    dag = _break_cyclic_edges(adj, cyclic_sccs)

    impacted_nodes, max_depth = _downstream_bfs(request.blocker_id, dag)
    impacted_teams = sorted(
        {node_map[nid].team for nid in impacted_nodes if node_map[nid].team}
    )
    blast_radius_count = len(impacted_nodes)
    risk_score = _compute_risk_score(
        impacted_count=blast_radius_count,
        total_allowed=len(node_ids),
        impacted_teams_count=len(impacted_teams),
        max_depth=max_depth,
        cycle_count=cycle_count,
    )

    digest_sha256 = _sha256_json(
        {
            "tenant_id": tenant_id,
            "blocker_id": request.blocker_id,
            "impacted_nodes": impacted_nodes,
            "impacted_teams": impacted_teams,
            "cycle_count": cycle_count,
            "sccs_broken": cyclic_sccs,
            "risk_score": risk_score,
        }
    )
    event_id = _sha256_json(
        {
            "event_type": EVENT_TYPE,
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
            "digest_sha256": digest_sha256,
        }
    )[:32]
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 4)

    cloudevent = {
        "specversion": "1.0",
        "id": event_id,
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": request.blocker_id,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "data": {
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            "blocker_id": request.blocker_id,
            "impacted_nodes": impacted_nodes,
            "impacted_teams": impacted_teams,
            "blast_radius_count": blast_radius_count,
            "cycle_count": cycle_count,
            "sccs_broken": cyclic_sccs,
            "risk_score": risk_score,
            "digest_sha256": digest_sha256,
        },
    }

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": elapsed_ms <= BLAST_RADIUS_SLA_MS,
        "measured_latency_ms": elapsed_ms,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "blocker_id": request.blocker_id,
        "impacted_nodes": impacted_nodes,
        "impacted_teams": impacted_teams,
        "blast_radius_count": blast_radius_count,
        "cycle_count": cycle_count,
        "sccs_broken": cyclic_sccs,
        "risk_score": risk_score,
    }
