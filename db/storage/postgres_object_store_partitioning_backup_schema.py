"""Schema validation for R40-F17 PostgreSQL/object-store partitioning."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F17"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.postgres_object_store_partitioning_backup.v1"
ENTITY_TABLE = "open_source_jira_plane_storage_partition_catalog_f17"

VALID_TIME_WINDOWS: frozenset[str] = frozenset({"daily", "weekly", "monthly"})
DEFAULT_PARTITION_MODULUS = 16
DEFAULT_TIME_WINDOW = "monthly"
DEFAULT_RETENTION_DAYS = 90
DEFAULT_ESTIMATED_ROWS = 1_000_000

_TABLE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,62}$")


@dataclass(frozen=True)
class BackupChunkSpec:
    """Validated object-store backup chunk descriptor."""

    chunk_id: str
    size_bytes: int
    content_digest: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize chunk metadata for manifest hashing."""
        return {
            "chunk_id": self.chunk_id,
            "content_digest": self.content_digest,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class StoragePartitionRequest:
    """Validated request payload for R40-F17 partitioning and backup."""

    table_name: str
    partition_modulus: int
    time_window: str
    retention_days: int
    backup_chunks: tuple[BackupChunkSpec, ...]
    estimated_rows: int


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_int_range(
    value: Any,
    field_name: str,
    *,
    min_value: int,
    max_value: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < min_value:
        raise ValueError(f"{field_name} must be >= {min_value}")
    if max_value is not None and value > max_value:
        raise ValueError(f"{field_name} must be <= {max_value}")
    return value


def _default_chunk(table_name: str) -> BackupChunkSpec:
    seed = f"synthetic-meta|{table_name}|v1".encode("utf-8")
    return BackupChunkSpec(
        chunk_id=f"{table_name}-meta-0001",
        size_bytes=4096,
        content_digest=hashlib.sha256(seed).hexdigest(),
    )


def _parse_chunk(raw: Any, idx: int) -> BackupChunkSpec:
    if not isinstance(raw, dict):
        raise ValueError(f"backup_chunks[{idx}] must be a dict")
    chunk_id = _require_non_empty_str(
        raw.get("chunk_id"), f"backup_chunks[{idx}].chunk_id"
    )
    size_bytes = _require_int_range(
        raw.get("size_bytes"),
        f"backup_chunks[{idx}].size_bytes",
        min_value=0,
    )
    digest_raw = raw.get("content_digest")
    if digest_raw is None:
        seed = f"{chunk_id}|{size_bytes}".encode("utf-8")
        content_digest = hashlib.sha256(seed).hexdigest()
    else:
        content_digest = _require_non_empty_str(
            digest_raw, f"backup_chunks[{idx}].content_digest"
        )
    return BackupChunkSpec(
        chunk_id=chunk_id,
        size_bytes=size_bytes,
        content_digest=content_digest,
    )


def validate_storage_partition_payload(
    payload: dict[str, Any],
) -> StoragePartitionRequest:
    """Strictly validate an R40-F17 partitioning and backup payload.

    Raises ValueError on any invalid or out-of-range field.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    table_raw = payload.get("table_name")
    table_name = _require_non_empty_str(table_raw, "table_name")
    if not _TABLE_NAME_RE.match(table_name):
        raise ValueError("table_name must match ^[a-z][a-z0-9_]{1,62}$")

    modulus_raw = payload.get("partition_modulus", DEFAULT_PARTITION_MODULUS)
    partition_modulus = _require_int_range(
        modulus_raw, "partition_modulus", min_value=2, max_value=128
    )

    window_raw = payload.get("time_window", DEFAULT_TIME_WINDOW)
    time_window = _require_non_empty_str(window_raw, "time_window").lower()
    if time_window not in VALID_TIME_WINDOWS:
        raise ValueError(
            f"time_window must be one of {sorted(VALID_TIME_WINDOWS)}"
        )

    retention_raw = payload.get("retention_days", DEFAULT_RETENTION_DAYS)
    retention_days = _require_int_range(
        retention_raw, "retention_days", min_value=7, max_value=3650
    )

    rows_raw = payload.get("estimated_rows", DEFAULT_ESTIMATED_ROWS)
    estimated_rows = _require_int_range(
        rows_raw, "estimated_rows", min_value=0
    )

    chunks_raw = payload.get("backup_chunks")
    if chunks_raw is None:
        backup_chunks = (_default_chunk(table_name),)
    else:
        if not isinstance(chunks_raw, list) or len(chunks_raw) == 0:
            raise ValueError("backup_chunks must be a non-empty list of dicts")
        backup_chunks = tuple(
            _parse_chunk(item, idx) for idx, item in enumerate(chunks_raw)
        )

    return StoragePartitionRequest(
        table_name=table_name,
        partition_modulus=partition_modulus,
        time_window=time_window,
        retention_days=retention_days,
        backup_chunks=backup_chunks,
        estimated_rows=estimated_rows,
    )
