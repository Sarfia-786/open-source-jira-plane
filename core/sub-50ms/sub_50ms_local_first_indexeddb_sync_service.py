"""R40-F05 Sub-50ms Local-First IndexedDB Sync DAG & cryptographic service."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
    validate_dag_kahn,
)

_DIR = Path(__file__).resolve().parent


def _load_sibling(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, _DIR / filename)
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_schema = _load_sibling(
    "sub_50ms_local_first_indexeddb_sync_schema.py",
    "core_sub50ms_schema",
)
_adapter = _load_sibling(
    "sub_50ms_local_first_indexeddb_sync_adapter.py",
    "core_sub50ms_adapter",
)

SCHEMA_VERSION = _schema.SCHEMA_VERSION
EVENT_TYPE = _schema.EVENT_TYPE
ENDPOINT_PATH = _schema.ENDPOINT_PATH
ENTITY_TABLE = _schema.ENTITY_TABLE
F05ValidationError = _schema.F05ValidationError


def execute_local_first_sync(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Evaluate mutation DAG, verify SHA-256 digests, and seal tamper-evident chain."""
    req = _schema.validate_f05_payload(payload)
    seal_adapter = _adapter.TamperEvidentSyncSealAdapter()

    dag_nodes = [
        {"node_id": m.mutation_id, "depends_on": list(m.depends_on)}
        for m in req.mutations
    ]
    try:
        dag = validate_dag_kahn(dag_nodes, max_nodes=512, max_depth=32)
    except ValueError as exc:
        raise F05ValidationError(str(exc), code="R40_F05_DAG_INVALID") from exc

    mut_by_id = {m.mutation_id: m for m in req.mutations}
    verified_digests: dict[str, str] = {}
    for mid in dag["execution_order"]:
        m = mut_by_id[mid]
        ok, digest = seal_adapter.verify_or_compute_digest(
            m.data, m.payload_digest
        )
        if not ok:
            raise F05ValidationError(
                f"SHA-256 digest mismatch on mutation '{mid}'.",
                code="R40_F05_DIGEST_MISMATCH",
            )
        verified_digests[mid] = digest

    canonical = {
        "schema_version": req.schema_version,
        "client_id": req.client_id,
        "base_checkpoint": req.base_checkpoint,
        "applied_order": dag["execution_order"],
        "verified_digests": verified_digests,
        "version": version,
    }
    payload_hash = compute_payload_hash(canonical)
    audit_checksum = compute_chained_checksum(
        prev_checksum=req.base_checkpoint,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status="completed",
        payload_hash=payload_hash,
        step_index=len(dag["execution_order"]),
    )
    seal = seal_adapter.seal_checkpoint(
        tenant_id=tenant_id,
        client_id=req.client_id,
        checkpoint_hash=audit_checksum,
        snapshot_payload=canonical,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": "R40-F05",
        "client_id": req.client_id,
        "base_checkpoint": req.base_checkpoint,
        "applied_order": dag["execution_order"],
        "dag_depth": dag["depth"],
        "verified_digests": verified_digests,
        "seal": seal,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
        "event_type": EVENT_TYPE,
    }
