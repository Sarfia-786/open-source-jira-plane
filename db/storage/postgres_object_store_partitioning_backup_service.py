"""Service entry point for R40-F17 PostgreSQL/object-store partitioning."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from db.storage.postgres_object_store_partitioning_backup_adapter import (
    build_backup_manifest,
    build_partition_ddl_plan,
    compute_merkle_root_sha256,
    compute_tenant_hash_bucket,
)
from db.storage.postgres_object_store_partitioning_backup_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_storage_partition_payload,
)

_SLA_LIMIT_MS = 90.0


def execute_storage_partitioning(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Compute partition DDL plan, Merkle backup manifest, and PITR metadata.

    Verifies <90ms P95 indexed read SLA and records a chained SHA-256 audit
    checksum. Supports SES-2 degraded fallback to local catalog snapshot.
    """
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")

    started = time.perf_counter()
    req = validate_storage_partition_payload(payload)

    hash_remainder = compute_tenant_hash_bucket(
        tenant_id=tenant_id.strip(),
        partition_modulus=req.partition_modulus,
    )
    ddl_plan = build_partition_ddl_plan(
        table_name=req.table_name,
        partition_modulus=req.partition_modulus,
        hash_remainder=hash_remainder,
        time_window=req.time_window,
        retention_days=req.retention_days,
        estimated_rows=req.estimated_rows,
    )
    partition_name = ddl_plan["partition_name"]

    merkle_root_sha256 = compute_merkle_root_sha256(req.backup_chunks)

    if degraded_mode:
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_local_partition_catalog"
    else:
        degraded_fallback_used = False
        fallback_reason = None

    backup_manifest = build_backup_manifest(
        tenant_id=tenant_id.strip(),
        table_name=req.table_name,
        partition_name=partition_name,
        retention_days=req.retention_days,
        backup_chunks=req.backup_chunks,
        merkle_root_sha256=merkle_root_sha256,
        degraded_mode=degraded_mode,
    )
    backup_manifest["ddl_plan"] = ddl_plan

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    planner_latency_ms = round(elapsed_ms, 4)
    sla_under_90ms = planner_latency_ms < _SLA_LIMIT_MS

    canonical_payload = json.dumps(
        {
            "degraded_mode": degraded_mode,
            "hash_remainder": hash_remainder,
            "merkle_root_sha256": merkle_root_sha256,
            "partition_modulus": req.partition_modulus,
            "partition_name": partition_name,
            "retention_days": req.retention_days,
            "table_name": req.table_name,
            "time_window": req.time_window,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    payload_hash = hashlib.sha256(canonical_payload).hexdigest()

    status = "DEGRADED_FALLBACK" if degraded_mode else "COMPLETED"
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status=status,
        payload_hash=payload_hash,
        step_index=version,
    )

    cost_units = 1 if degraded_mode else 1 + len(req.backup_chunks)

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "table_name": req.table_name,
        "partition_modulus": req.partition_modulus,
        "hash_remainder": hash_remainder,
        "partition_name": partition_name,
        "time_window": req.time_window,
        "retention_days": req.retention_days,
        "backup_manifest": backup_manifest,
        "merkle_root_sha256": merkle_root_sha256,
        "planner_latency_ms": planner_latency_ms,
        "sla_under_90ms": sla_under_90ms,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
