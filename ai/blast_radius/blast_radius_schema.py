"""Schema validation for R40-F49 dependency blast radius requests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True)
class DependencyNode:
    """Single node in the cross-team dependency graph."""

    id: str
    team: str
    workspace_id: str


@dataclass(frozen=True)
class DependencyEdge:
    """Directed edge from upstream blocker node to downstream dependent."""

    source: str
    target: str


@dataclass(frozen=True)
class BlastRadiusRequest:
    """Validated input request for blast radius analysis."""

    blocker_id: str
    nodes: tuple[DependencyNode, ...]
    edges: tuple[DependencyEdge, ...]
    allowed_workspaces: tuple[str, ...]
    schema_version: str = SCHEMA_VERSION


def _parse_nodes(raw_nodes: Any) -> tuple[DependencyNode, ...]:
    """Validate and convert raw node entries."""
    if not isinstance(raw_nodes, list):
        raise ValueError("nodes must be a list of dicts")
    nodes: list[DependencyNode] = []
    for entry in raw_nodes:
        if not isinstance(entry, dict):
            raise ValueError("each node must be a dict")
        node_id = entry.get("id")
        team = entry.get("team")
        workspace_id = entry.get("workspace_id")
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("node.id must be a non-empty str")
        if not isinstance(team, str):
            raise ValueError("node.team must be a str")
        if not isinstance(workspace_id, str):
            raise ValueError("node.workspace_id must be a str")
        nodes.append(
            DependencyNode(
                id=node_id.strip(),
                team=team.strip(),
                workspace_id=workspace_id.strip(),
            )
        )
    return tuple(nodes)


def _parse_edges(raw_edges: Any) -> tuple[DependencyEdge, ...]:
    """Validate and convert raw edge entries."""
    if not isinstance(raw_edges, list):
        raise ValueError("edges must be a list of dicts")
    edges: list[DependencyEdge] = []
    for entry in raw_edges:
        if not isinstance(entry, dict):
            raise ValueError("each edge must be a dict")
        source = entry.get("from")
        target = entry.get("to")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("edge.from must be a non-empty str")
        if not isinstance(target, str) or not target.strip():
            raise ValueError("edge.to must be a non-empty str")
        edges.append(
            DependencyEdge(source=source.strip(), target=target.strip())
        )
    return tuple(edges)


def validate_blast_radius_request(
    payload: dict[str, Any],
) -> BlastRadiusRequest:
    """Validate and normalize an R40-F49 request payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")

    blocker_id = payload.get("blocker_id")
    if not isinstance(blocker_id, str) or not blocker_id.strip():
        raise ValueError("blocker_id must be a non-empty str")

    raw_workspaces = payload.get("allowed_workspaces")
    if not isinstance(raw_workspaces, list):
        raise ValueError("allowed_workspaces must be a list[str]")
    allowed: list[str] = []
    for ws in raw_workspaces:
        if not isinstance(ws, str):
            raise ValueError("allowed_workspaces entries must be str")
        allowed.append(ws.strip())

    return BlastRadiusRequest(
        blocker_id=blocker_id.strip(),
        nodes=_parse_nodes(payload.get("nodes")),
        edges=_parse_edges(payload.get("edges")),
        allowed_workspaces=tuple(allowed),
        schema_version=schema_version,
    )
