"""Schema validation for R40-F40 final platform integration plans."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

CANONICAL_REPOS: frozenset[str] = frozenset(
    {"R03", "R08", "R11", "R15", "R38", "R40"}
)
EXPECTED_WAVE: str = "Wave-2"
SCHEMA_VERSION: str = "internal.core.v1"
FEATURE_ID: str = "R40-F40"


@dataclass(frozen=True)
class WorkflowNode:
    """Validated node in a cross-repo integration workflow DAG."""

    id: str
    repo: str
    capability: str


@dataclass(frozen=True)
class WorkflowEdge:
    """Validated directed edge between two workflow DAG nodes."""

    source: str
    target: str


@dataclass(frozen=True)
class FinalPlatformIntegrationRequest:
    """Validated payload for executing R40-F40 platform integration."""

    participating_repos: tuple[str, ...]
    workflow_nodes: tuple[WorkflowNode, ...]
    workflow_edges: tuple[WorkflowEdge, ...]
    standalone_verified: bool
    wave: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def validate_invocation_metadata(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
) -> tuple[str, str, str]:
    """Validate required multi-tenant invocation identifiers."""
    clean_tenant = _require_non_empty_str(tenant_id, "tenant_id")
    clean_actor = _require_non_empty_str(actor_id, "actor_id")
    clean_idem = _require_non_empty_str(idempotency_key, "idempotency_key")
    return clean_tenant, clean_actor, clean_idem


def _validate_participating_repos(raw_repos: Any) -> tuple[str, ...]:
    if not isinstance(raw_repos, list) or not raw_repos:
        raise ValueError("participating_repos must be a non-empty list")

    normalized: list[str] = []
    seen: set[str] = set()
    for idx, repo in enumerate(raw_repos):
        repo_id = _require_non_empty_str(repo, f"participating_repos[{idx}]")
        if repo_id in seen:
            raise ValueError(
                f"Duplicate repo in participating_repos: {repo_id}"
            )
        seen.add(repo_id)
        normalized.append(repo_id)

    repo_set = frozenset(normalized)
    is_subset = repo_set.issubset(CANONICAL_REPOS)
    is_superset = repo_set.issuperset(CANONICAL_REPOS)
    if not (is_subset or is_superset):
        expected = ", ".join(sorted(CANONICAL_REPOS))
        raise ValueError(
            "participating_repos must be a subset or superset of "
            f"[{expected}]"
        )
    return tuple(normalized)


def _validate_nodes(
    raw_nodes: Any,
    participating_repos: frozenset[str],
) -> tuple[WorkflowNode, ...]:
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("workflow_nodes must be a non-empty list")

    nodes: list[WorkflowNode] = []
    seen_ids: set[str] = set()
    for idx, raw_node in enumerate(raw_nodes):
        if not isinstance(raw_node, dict):
            raise ValueError(f"workflow_nodes[{idx}] must be a dict")
        node_id = _require_non_empty_str(
            raw_node.get("id"),
            f"workflow_nodes[{idx}].id",
        )
        repo = _require_non_empty_str(
            raw_node.get("repo"),
            f"workflow_nodes[{idx}].repo",
        )
        capability = _require_non_empty_str(
            raw_node.get("capability"),
            f"workflow_nodes[{idx}].capability",
        )
        if node_id in seen_ids:
            raise ValueError(f"Duplicate workflow node id: {node_id}")
        if repo not in participating_repos:
            raise ValueError(
                f"workflow_nodes[{idx}].repo '{repo}' is not in "
                "participating_repos"
            )
        seen_ids.add(node_id)
        nodes.append(
            WorkflowNode(id=node_id, repo=repo, capability=capability)
        )
    return tuple(nodes)


def _validate_edges(
    raw_edges: Any,
    node_ids: frozenset[str],
) -> tuple[WorkflowEdge, ...]:
    if not isinstance(raw_edges, list):
        raise ValueError("workflow_edges must be a list")

    edges: list[WorkflowEdge] = []
    for idx, raw_edge in enumerate(raw_edges):
        if not isinstance(raw_edge, dict):
            raise ValueError(f"workflow_edges[{idx}] must be a dict")
        source = _require_non_empty_str(
            raw_edge.get("from"),
            f"workflow_edges[{idx}].from",
        )
        target = _require_non_empty_str(
            raw_edge.get("to"),
            f"workflow_edges[{idx}].to",
        )
        if source not in node_ids:
            raise ValueError(
                f"workflow_edges[{idx}].from '{source}' not in workflow_nodes"
            )
        if target not in node_ids:
            raise ValueError(
                f"workflow_edges[{idx}].to '{target}' not in workflow_nodes"
            )
        edges.append(WorkflowEdge(source=source, target=target))
    return tuple(edges)


def validate_integration_payload(
    payload: dict[str, Any],
) -> FinalPlatformIntegrationRequest:
    """Validate an incoming R40-F40 integration payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    wave = _require_non_empty_str(payload.get("wave"), "wave")
    if wave != EXPECTED_WAVE:
        raise ValueError(f"wave must be '{EXPECTED_WAVE}', got '{wave}'")

    standalone_verified = payload.get("standalone_verified")
    if not isinstance(standalone_verified, bool) or not standalone_verified:
        raise ValueError("standalone_verified must be boolean True")

    participating_repos = _validate_participating_repos(
        payload.get("participating_repos")
    )
    repo_set = frozenset(participating_repos)
    workflow_nodes = _validate_nodes(payload.get("workflow_nodes"), repo_set)
    node_ids = frozenset(node.id for node in workflow_nodes)
    workflow_edges = _validate_edges(payload.get("workflow_edges"), node_ids)

    return FinalPlatformIntegrationRequest(
        participating_repos=participating_repos,
        workflow_nodes=workflow_nodes,
        workflow_edges=workflow_edges,
        standalone_verified=standalone_verified,
        wave=wave,
    )
