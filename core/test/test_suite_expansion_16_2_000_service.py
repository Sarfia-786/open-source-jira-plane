"""R40-F01 Test Suite Expansion deterministic DAG compiler & pipeline service."""

from __future__ import annotations

from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
    validate_dag_kahn,
)

from core.test.test_suite_expansion_16_2_000_schema import (
    EVENT_TYPE,
    MAX_DAG_DEPTH,
    MAX_DAG_NODES,
    SCHEMA_VERSION,
    F01ValidationError,
    validate_f01_payload,
)


def execute_test_suite_expansion(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Compile bounded DAG and produce SHA-256 chained checkpointed state."""
    req = validate_f01_payload(payload)
    node_dicts = [n.to_dict() for n in req.nodes]
    try:
        compiled = validate_dag_kahn(
            node_dicts, max_nodes=MAX_DAG_NODES, max_depth=MAX_DAG_DEPTH
        )
    except ValueError as exc:
        raise F01ValidationError(str(exc), code="R40_F01_DAG_INVALID") from exc

    canonical = {
        "schema_version": req.schema_version,
        "suite_name": req.suite_name,
        "target_test_count": req.target_test_count,
        "nodes": node_dicts,
        "metadata": req.metadata,
        "version": version,
    }
    payload_hash = compute_payload_hash(canonical)
    prev = "0" * 64
    transitions: list[dict[str, Any]] = []
    for idx, stage in enumerate(
        ("queued", "compiling", "executing", "checkpointed", "completed")
    ):
        chk = compute_chained_checksum(
            prev_checksum=prev,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            status=stage,
            payload_hash=payload_hash,
            step_index=idx,
        )
        transitions.append(
            {"step_index": idx, "status": stage, "audit_checksum": chk}
        )
        prev = chk

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": "R40-F01",
        "suite_name": req.suite_name,
        "target_test_count": req.target_test_count,
        "compiled_dag": compiled,
        "transitions": transitions,
        "payload_hash": payload_hash,
        "audit_checksum": prev,
        "event_type": EVENT_TYPE,
    }
