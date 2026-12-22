"""Validation schemas for R40-F41 AI Spec-to-Epic Decomposer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F41"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = (
    "com.kestrel.r40." "ai_spec_to_epic_decomposer_acceptance_criteria.v1"
)
MIN_EPICS = 1
MAX_EPICS = 20
DEFAULT_MAX_EPICS = 5


@dataclass(frozen=True)
class DependencyEdge:
    """Directed dependency edge between two node identifiers."""

    source: str
    target: str


@dataclass(frozen=True)
class SpecDecomposerRequest:
    """Validated request payload for spec decomposition."""

    schema_version: str
    spec_title: str
    spec_body: str
    max_epics: int
    dependencies: tuple[DependencyEdge, ...]


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _parse_max_epics(value: Any) -> int:
    if value is None:
        return DEFAULT_MAX_EPICS
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("max_epics must be an integer")
    if value < MIN_EPICS or value > MAX_EPICS:
        raise ValueError(
            f"max_epics must be between {MIN_EPICS} and {MAX_EPICS}"
        )
    return value


def _parse_dependencies(raw: Any) -> tuple[DependencyEdge, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, (list, tuple)):
        raise ValueError("dependencies must be a list of edge objects")
    edges: list[DependencyEdge] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, Mapping):
            raise ValueError(f"dependencies[{idx}] must be a mapping")
        source = _require_non_empty_str(
            item.get("from"), f"dependencies[{idx}].from"
        )
        target = _require_non_empty_str(
            item.get("to"), f"dependencies[{idx}].to"
        )
        edges.append(DependencyEdge(source=source, target=target))
    return tuple(edges)


def validate_request(payload: Mapping[str, Any]) -> SpecDecomposerRequest:
    """Validate and normalize an R40-F41 request payload."""
    if not isinstance(payload, Mapping):
        raise ValueError("payload must be a mapping")
    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")
    spec_title = _require_non_empty_str(
        payload.get("spec_title"), "spec_title"
    )
    spec_body = _require_non_empty_str(payload.get("spec_body"), "spec_body")
    max_epics = _parse_max_epics(payload.get("max_epics"))
    dependencies = _parse_dependencies(payload.get("dependencies"))
    return SpecDecomposerRequest(
        schema_version=schema_version,
        spec_title=spec_title,
        spec_body=spec_body,
        max_epics=max_epics,
        dependencies=dependencies,
    )
