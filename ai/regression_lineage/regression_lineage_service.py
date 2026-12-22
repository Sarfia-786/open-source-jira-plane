"""Core service logic for R40-F45 regression lineage analysis."""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from typing import Any

from .regression_lineage_schema import (
    LineageEdge,
    RegressionLineageRequest,
    SuspectCommit,
)

CLOUDEVENT_TYPE = (
    "com.kestrel.r40.root_cause_bug_clustering_regression_lineage.v1"
)
CLOUDEVENT_SOURCE = "urn:kestrel:r40:f45:regression-lineage"

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]{8,}\b")
_API_TOKEN_RE = re.compile(
    r"\b(?:sk|pk|ghp|gho|glpat|xoxb|xoxp|AKIA)[-_A-Za-z0-9]{8,}\b"
)
_IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b"
)


def scrub_pii(text: str) -> tuple[str, int]:
    """Redact emails, bearer/API tokens, and IPv4 addresses from text."""
    scrubbed = text
    redacted_count = 0

    scrubbed, count = _BEARER_RE.subn("Bearer [REDACTED_TOKEN]", scrubbed)
    redacted_count += count

    scrubbed, count = _API_TOKEN_RE.subn("[REDACTED_TOKEN]", scrubbed)
    redacted_count += count

    scrubbed, count = _EMAIL_RE.subn("[REDACTED_EMAIL]", scrubbed)
    redacted_count += count

    scrubbed, count = _IPV4_RE.subn("[REDACTED_IP]", scrubbed)
    redacted_count += count

    return scrubbed, redacted_count


def compute_fingerprint(scrubbed_stacktrace: str) -> str:
    """Compute a deterministic SHA-256 fingerprint for a stacktrace."""
    normalized_lines = [
        line.strip()
        for line in scrubbed_stacktrace.splitlines()
        if line.strip()
    ]
    canonical = "\n".join(normalized_lines)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def rank_suspect_commits(
    scrubbed_stacktrace: str,
    suspect_commits: tuple[SuspectCommit, ...],
) -> list[dict[str, Any]]:
    """Rank suspect commits by file and frame overlap with a stacktrace."""
    lowered_trace = scrubbed_stacktrace.lower()
    ranked: list[dict[str, Any]] = []

    for commit in suspect_commits:
        matched_files: list[str] = []
        for file_path in commit.files:
            normalized_path = file_path.replace("\\", "/").lower()
            basename = normalized_path.rsplit("/", 1)[-1]
            if normalized_path in lowered_trace or basename in lowered_trace:
                matched_files.append(file_path)

        ranked.append(
            {
                "sha": commit.sha,
                "pr_number": commit.pr_number,
                "overlap_count": len(matched_files),
                "matched_files": matched_files,
                "files": list(commit.files),
            }
        )

    ranked.sort(
        key=lambda entry: (
            -int(entry["overlap_count"]),
            int(entry["pr_number"]),
            str(entry["sha"]),
        )
    )
    return ranked


def validate_lineage_dag(edges: tuple[LineageEdge, ...]) -> list[str]:
    """Validate that lineage edges form a DAG using Kahn's algorithm."""
    adjacency: dict[str, list[str]] = {}
    in_degree: dict[str, int] = {}

    for edge in edges:
        if edge.source not in adjacency:
            adjacency[edge.source] = []
        if edge.target not in adjacency:
            adjacency[edge.target] = []
        in_degree.setdefault(edge.source, 0)
        in_degree.setdefault(edge.target, 0)

        adjacency[edge.source].append(edge.target)
        in_degree[edge.target] += 1

    queue: deque[str] = deque(
        sorted(node for node, degree in in_degree.items() if degree == 0)
    )
    topological_order: list[str] = []

    while queue:
        current = queue.popleft()
        topological_order.append(current)
        for neighbor in sorted(adjacency[current]):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if len(topological_order) != len(in_degree):
        raise ValueError("Cycle detected in issue-commit-error lineage DAG.")

    return topological_order


def _compute_digest(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def analyze_regression_lineage(
    request: RegressionLineageRequest,
) -> dict[str, Any]:
    """Execute PII scrubbing, fingerprinting, ranking, and DAG validation."""
    scrubbed_stacktrace, pii_redacted_count = scrub_pii(request.stacktrace)
    fingerprint_sha256 = compute_fingerprint(scrubbed_stacktrace)
    ranked_suspects = rank_suspect_commits(
        scrubbed_stacktrace,
        request.suspect_commits,
    )
    top_suspect_commit = ranked_suspects[0] if ranked_suspects else None
    topological_order = validate_lineage_dag(request.lineage_edges)

    sourcemap_enabled = request.sourcemap_release is not None
    sourcemap_hook = {
        "hook": "r07_sourcemap_resolution",
        "enabled": sourcemap_enabled,
        "release": request.sourcemap_release,
        "status": "ready" if sourcemap_enabled else "skipped",
    }

    digest_payload = {
        "fingerprint_sha256": fingerprint_sha256,
        "pii_redacted_count": pii_redacted_count,
        "top_suspect_commit": top_suspect_commit,
        "ranked_suspects": ranked_suspects,
        "topological_order": topological_order,
        "dag_acyclic": True,
        "sourcemap_hook": sourcemap_hook,
    }
    digest_sha256 = _compute_digest(digest_payload)

    cloudevent = {
        "specversion": "1.0",
        "id": digest_sha256[:32],
        "source": CLOUDEVENT_SOURCE,
        "type": CLOUDEVENT_TYPE,
        "datacontenttype": "application/json",
        "data": {
            "fingerprint_sha256": fingerprint_sha256,
            "pii_redacted_count": pii_redacted_count,
            "top_suspect_commit": top_suspect_commit,
            "dag_acyclic": True,
            "sourcemap_release": request.sourcemap_release,
            "digest_sha256": digest_sha256,
        },
    }

    return {
        "schema_version": request.schema_version,
        "scrubbed_stacktrace": scrubbed_stacktrace,
        "pii_redacted_count": pii_redacted_count,
        "fingerprint_sha256": fingerprint_sha256,
        "top_suspect_commit": top_suspect_commit,
        "ranked_suspects": ranked_suspects,
        "topological_order": topological_order,
        "dag_acyclic": True,
        "sourcemap_hook": sourcemap_hook,
        "digest_sha256": digest_sha256,
        "sla_met": True,
        "cloudevent": cloudevent,
    }


__all__ = [
    "CLOUDEVENT_SOURCE",
    "CLOUDEVENT_TYPE",
    "analyze_regression_lineage",
    "compute_fingerprint",
    "rank_suspect_commits",
    "scrub_pii",
    "validate_lineage_dag",
]
