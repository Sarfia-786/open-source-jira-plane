"""Schema and validation for R40-F13 CloudEvents durable workflow bridge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F13"
SCHEMA_VERSION = "contracts.workflow.cloudevents.v1"
EVENT_TYPE = "com.kestrel.r40.r03_cloudevents_durable_workflow_bridge.v1"

ALLOWED_CONNECTORS = frozenset({"n8n", "temporal", "webhook", "internal"})
DEFAULT_CONNECTOR = "n8n"
DEFAULT_MAX_RETRIES = 5
MAX_WORKFLOW_ID_LEN = 128
MIN_RETRIES = 1
MAX_RETRIES = 10


@dataclass(frozen=True)
class CloudEventInput:
    """Validated CloudEvent-like input record."""

    event_id: str
    type: str
    source: str
    data: dict[str, Any]
    max_retries: int = DEFAULT_MAX_RETRIES


@dataclass(frozen=True)
class DagNodeInput:
    """Validated workflow DAG node."""

    node_id: str
    depends_on: tuple[str, ...]


@dataclass(frozen=True)
class CloudEventsBridgePayload:
    """Validated payload for R40-F13 bridge execution."""

    schema_version: str
    workflow_id: str
    target_connector: str
    events: tuple[CloudEventInput, ...]
    dag_nodes: tuple[DagNodeInput, ...]


def _require_non_empty_str(
    value: Any,
    field_name: str,
    max_len: int | None = None,
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    cleaned = value.strip()
    if max_len is not None and len(cleaned) > max_len:
        raise ValueError(
            f"{field_name} exceeds maximum length of {max_len} characters"
        )
    return cleaned


def _require_int_in_range(
    value: Any,
    field_name: str,
    low: int,
    high: int,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < low or value > high:
        raise ValueError(
            f"{field_name} must be between {low} and {high} inclusive"
        )
    return value


def _validate_event(raw: Any, index: int) -> CloudEventInput:
    if not isinstance(raw, dict):
        raise ValueError(f"events[{index}] must be a dict")
    event_id = _require_non_empty_str(
        raw.get("event_id"),
        f"events[{index}].event_id",
    )
    event_type = _require_non_empty_str(
        raw.get("type"),
        f"events[{index}].type",
    )
    source = _require_non_empty_str(
        raw.get("source"),
        f"events[{index}].source",
    )
    data = raw.get("data")
    if not isinstance(data, dict):
        raise ValueError(f"events[{index}].data must be a dict")
    raw_retries = raw.get("max_retries", DEFAULT_MAX_RETRIES)
    max_retries = _require_int_in_range(
        raw_retries,
        f"events[{index}].max_retries",
        MIN_RETRIES,
        MAX_RETRIES,
    )
    return CloudEventInput(
        event_id=event_id,
        type=event_type,
        source=source,
        data=dict(data),
        max_retries=max_retries,
    )


def _validate_dag_nodes(raw_nodes: Any) -> tuple[DagNodeInput, ...]:
    if raw_nodes is None:
        return ()
    if not isinstance(raw_nodes, list):
        raise ValueError("dag_nodes must be a list when provided")
    validated: list[DagNodeInput] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw_nodes):
        if not isinstance(item, dict):
            raise ValueError(f"dag_nodes[{idx}] must be a dict")
        node_id = _require_non_empty_str(
            item.get("node_id"),
            f"dag_nodes[{idx}].node_id",
        )
        if node_id in seen:
            raise ValueError(f"Duplicate dag node_id: {node_id}")
        seen.add(node_id)
        deps_raw = item.get("depends_on", [])
        if not isinstance(deps_raw, list):
            raise ValueError(f"dag_nodes[{idx}].depends_on must be a list")
        deps: list[str] = []
        for dep_idx, dep in enumerate(deps_raw):
            deps.append(
                _require_non_empty_str(
                    dep,
                    f"dag_nodes[{idx}].depends_on[{dep_idx}]",
                )
            )
        validated.append(DagNodeInput(node_id=node_id, depends_on=tuple(deps)))
    return tuple(validated)


def validate_cloudevents_payload(
    payload: dict[str, Any],
) -> CloudEventsBridgePayload:
    """Validate and normalize an R40-F13 CloudEvents bridge payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be '{SCHEMA_VERSION}', "
            f"got {schema_version!r}"
        )

    workflow_id = _require_non_empty_str(
        payload.get("workflow_id"),
        "workflow_id",
        max_len=MAX_WORKFLOW_ID_LEN,
    )

    connector = payload.get("target_connector", DEFAULT_CONNECTOR)
    if not isinstance(connector, str) or connector not in ALLOWED_CONNECTORS:
        allowed = ", ".join(sorted(ALLOWED_CONNECTORS))
        raise ValueError(
            f"target_connector must be one of ({allowed}), got {connector!r}"
        )

    raw_events = payload.get("events")
    if not isinstance(raw_events, list) or len(raw_events) == 0:
        raise ValueError("events must be a non-empty list")
    events = tuple(
        _validate_event(raw, idx) for idx, raw in enumerate(raw_events)
    )

    dag_nodes = _validate_dag_nodes(payload.get("dag_nodes"))

    return CloudEventsBridgePayload(
        schema_version=schema_version,
        workflow_id=workflow_id,
        target_connector=connector,
        events=events,
        dag_nodes=dag_nodes,
    )
