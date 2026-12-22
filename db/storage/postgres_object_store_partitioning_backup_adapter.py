"""Cryptographic and DDL adapter utilities for R40-F17 storage partitioning."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from db.storage.postgres_object_store_partitioning_backup_schema import (
    BackupChunkSpec,
)


def compute_tenant_hash_bucket(
    *,
    tenant_id: str,
    partition_modulus: int,
) -> int:
    """Return deterministic tenant bucket in [0, partition_modulus)."""
    digest_hex = hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()
    return int(digest_hex[:8], 16) % partition_modulus


def compute_merkle_root_sha256(
    backup_chunks: tuple[BackupChunkSpec, ...],
) -> str:
    """Compute a binary SHA-256 Merkle root over backup chunk digests."""
    if not backup_chunks:
        return hashlib.sha256(b"").hexdigest()

    leaves: list[str] = []
    for chunk in sorted(backup_chunks, key=lambda c: c.chunk_id):
        leaf_payload = (
            f"{chunk.chunk_id}|{chunk.size_bytes}|{chunk.content_digest}"
        ).encode("utf-8")
        leaves.append(hashlib.sha256(leaf_payload).hexdigest())

    level = leaves
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            combined = f"{left}{right}".encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]


def build_partition_ddl_plan(
    *,
    table_name: str,
    partition_modulus: int,
    hash_remainder: int,
    time_window: str,
    retention_days: int,
    estimated_rows: int,
) -> dict[str, Any]:
    """Generate PostgreSQL PARTITION OF DDL metadata for a tenant bucket."""
    partition_name = f"{table_name}_p{hash_remainder:03d}_{time_window}"
    ddl_sql = (
        f"CREATE TABLE IF NOT EXISTS {partition_name} "
        f"PARTITION OF {table_name} "
        f"FOR VALUES WITH (MODULUS {partition_modulus}, "
        f"REMAINDER {hash_remainder});"
    )
    rows_per_partition = estimated_rows // partition_modulus
    return {
        "partition_name": partition_name,
        "parent_table": table_name,
        "hash_remainder": hash_remainder,
        "partition_modulus": partition_modulus,
        "time_window": time_window,
        "retention_days": retention_days,
        "estimated_rows_per_partition": rows_per_partition,
        "ddl_sql": ddl_sql,
    }


def build_backup_manifest(
    *,
    tenant_id: str,
    table_name: str,
    partition_name: str,
    retention_days: int,
    backup_chunks: tuple[BackupChunkSpec, ...],
    merkle_root_sha256: str,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Construct object-store backup manifest with PITR WAL metadata."""
    total_bytes = sum(chunk.size_bytes for chunk in backup_chunks)
    wal_seed = (
        f"wal|{tenant_id}|{partition_name}|{merkle_root_sha256}"
    ).encode("utf-8")
    wal_digest = hashlib.sha256(wal_seed).hexdigest()
    lsn_hi = int(wal_digest[:8], 16)
    lsn_lo = int(wal_digest[8:16], 16)
    recovery_target_lsn = f"{lsn_hi:X}/{lsn_lo:08X}"

    catalog_source = (
        "local_metadata_snapshot" if degraded_mode else "object_store_archive"
    )
    manifest_id_seed = json.dumps(
        {
            "merkle_root_sha256": merkle_root_sha256,
            "partition_name": partition_name,
            "tenant_id": tenant_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    manifest_id = "bkp_" + hashlib.sha256(manifest_id_seed).hexdigest()[:20]

    return {
        "manifest_id": manifest_id,
        "table_name": table_name,
        "partition_name": partition_name,
        "catalog_source": catalog_source,
        "retention_days": retention_days,
        "chunk_count": len(backup_chunks),
        "total_size_bytes": total_bytes,
        "merkle_root_sha256": merkle_root_sha256,
        "chunks": [chunk.to_dict() for chunk in backup_chunks],
        "pitr_wal_metadata": {
            "recovery_target_lsn": recovery_target_lsn,
            "wal_segment_sha256": wal_digest,
            "timeline_id": 1,
            "archive_mode": "always",
        },
    }
