"""Service entrypoint for R40-F13 CloudEvents durable workflow bridge."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
    validate_dag_kahn,
)

from integrations.n8n.r03_cloudevents_durable_workflow_bridge_adapter import (
    build_outbox_entries,
)
from integrations.n8n.r03_cloudevents_durable_workflow_bridge_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    DagNodeInput,
    validate_cloudevents_payload,
)

SLA_ENQUEUE_MS = 50.0
GENESIS_CHECKSUM = "0" * 64


def _validate_dag_plan(dag_nodes: tuple[DagNodeInput, ...]) -> dict[str, Any]:
    if not dag_nodes:
        return {"validated": True, "order": [], "node_count": 0}

    node_dicts = [
        {"node_id": n.node_id, "depends_on": list(n.depends_on)}
        for n in dag_nodes
    ]
    try:
        result = validate_dag_kahn(node_dicts)
    except ValueError:
        raise
    except (TypeError, AttributeError):
        adjacency = {n.node_id: list(n.depends_on) for n in dag_nodes}
        result = validate_dag_kahn(adjacency)

    if isinstance(result, dict):
        return result
    order = list(result)
    return {
        "validated": True,
        "order": order,
        "node_count": len(order),
    }


def _compute_audit_checksum(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload_hash: str,
    version: int,
    degraded_mode: bool = False,
) -> str:
    """Compute chained SHA-256 audit checksum via plane.r40_batch1.engine."""
    return str(
        compute_chained_checksum(
            prev_checksum=GENESIS_CHECKSUM,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
            payload_hash=payload_hash,
            step_index=version,
        )
    )


def execute_cloudevents_bridge(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F13 CloudEvents & durable workflow bridge."""
    started_at = time.perf_counter()

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be an integer >= 1")

    validated = validate_cloudevents_payload(payload)
    dag_plan = _validate_dag_plan(validated.dag_nodes)

    outbox_entries = build_outbox_entries(
        tenant_id=tenant_id.strip(),
        idempotency_key=idempotency_key.strip(),
        workflow_id=validated.workflow_id,
        target_connector=validated.target_connector,
        events=validated.events,
        degraded_mode=degraded_mode,
    )

    payload_hash = compute_payload_hash(payload)
    audit_checksum = _compute_audit_checksum(
        tenant_id=tenant_id.strip(),
        idempotency_key=idempotency_key.strip(),
        payload_hash=payload_hash,
        version=version,
    )

    enqueue_latency_ms = round((time.perf_counter() - started_at) * 1000.0, 4)
    sla_under_50ms = enqueue_latency_ms < SLA_ENQUEUE_MS

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "workflow_id": validated.workflow_id,
        "target_connector": validated.target_connector,
        "enqueued_count": len(outbox_entries),
        "outbox_entries": outbox_entries,
        "dag_plan": dag_plan,
        "enqueue_latency_ms": enqueue_latency_ms,
        "sla_under_50ms": sla_under_50ms,
        "degraded_fallback_used": bool(degraded_mode),
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
