"""Schema validation and types for R40-F65 WORM audit log sink."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
FEATURE_ID = "R40-F65"
COMPACTION_FORMAT = "parquet-hourly"
DEFAULT_RETENTION_YEARS = 7
DEFAULT_PREV_CHAIN_HASH = "0" * 64
DEFAULT_BULK_ANOMALY_THRESHOLD = 10
_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


def canonical_json(value: Any) -> str:
    """Serialize a value deterministically as compact canonical JSON."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def sha256_hex(data: str) -> str:
    """Compute a lowercase SHA-256 hex digest for UTF-8 text."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Ensure a field value is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_positive_int(value: Any, field_name: str) -> int:
    """Ensure a field value is an integer >= 1 (excluding booleans)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field_name} must be an integer >= 1")
    return value


def _validate_hex64(value: Any, field_name: str) -> str:
    """Ensure a field value is a 64-character hexadecimal string."""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or not all(ch in _HEX_CHARS for ch in value)
    ):
        raise ValueError(f"{field_name} must be a 64-char hex string")
    return value.lower()


@dataclass(frozen=True)
class WormAuditEvent:
    """Validated field-level audit event."""

    entity_id: str
    field_name: str
    old_value: Any
    new_value: Any
    actor_id: str

    def to_dict(self) -> dict[str, Any]:
        """Convert event to a plain dictionary."""
        return {
            "actor_id": self.actor_id,
            "entity_id": self.entity_id,
            "field_name": self.field_name,
            "new_value": self.new_value,
            "old_value": self.old_value,
        }


@dataclass(frozen=True)
class WormAuditLogInput:
    """Validated input payload for R40-F65."""

    schema_version: str
    sink_bucket: str
    retention_years: int
    prev_chain_hash: str
    events: tuple[WormAuditEvent, ...]
    bulk_anomaly_threshold: int


@dataclass(frozen=True)
class WormAuditLogResult:
    """Structured result for R40-F65 execution."""

    feature_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    sink_bucket: str
    retention_years: int
    worm_compliant: bool
    chained_entries: list[dict[str, Any]]
    head_chain_hash: str
    merkle_root: str
    bulk_edit_anomaly: bool
    compaction_format: str
    digest_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Convert result to a plain dictionary."""
        return {
            "feature_id": self.feature_id,
            "tenant_id": self.tenant_id,
            "actor_id": self.actor_id,
            "idempotency_key": self.idempotency_key,
            "sink_bucket": self.sink_bucket,
            "retention_years": self.retention_years,
            "worm_compliant": self.worm_compliant,
            "chained_entries": self.chained_entries,
            "head_chain_hash": self.head_chain_hash,
            "merkle_root": self.merkle_root,
            "bulk_edit_anomaly": self.bulk_edit_anomaly,
            "compaction_format": self.compaction_format,
            "digest_sha256": self.digest_sha256,
        }


def _validate_event(item: Any, index: int) -> WormAuditEvent:
    """Validate a single event dictionary."""
    if not isinstance(item, dict):
        raise ValueError(f"events[{index}] must be a dict")
    if "old_value" not in item:
        raise ValueError(f"events[{index}].old_value is required")
    if "new_value" not in item:
        raise ValueError(f"events[{index}].new_value is required")
    entity_id = _require_non_empty_str(
        item.get("entity_id"),
        f"events[{index}].entity_id",
    )
    field_name = _require_non_empty_str(
        item.get("field_name"),
        f"events[{index}].field_name",
    )
    actor_id = _require_non_empty_str(
        item.get("actor_id"),
        f"events[{index}].actor_id",
    )
    return WormAuditEvent(
        entity_id=entity_id,
        field_name=field_name,
        old_value=item["old_value"],
        new_value=item["new_value"],
        actor_id=actor_id,
    )


def validate_worm_audit_log_payload(
    payload: dict[str, Any],
) -> WormAuditLogInput:
    """Validate an incoming R40-F65 payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")
    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal {SCHEMA_VERSION!r}")
    sink_bucket = _require_non_empty_str(
        payload.get("sink_bucket"),
        "sink_bucket",
    )
    retention_years = _require_positive_int(
        payload.get("retention_years", DEFAULT_RETENTION_YEARS),
        "retention_years",
    )
    prev_chain_hash = _validate_hex64(
        payload.get("prev_chain_hash", DEFAULT_PREV_CHAIN_HASH),
        "prev_chain_hash",
    )
    raw_events = payload.get("events")
    if not isinstance(raw_events, list) or not raw_events:
        raise ValueError("events must be a non-empty list")
    events = tuple(
        _validate_event(item, idx) for idx, item in enumerate(raw_events)
    )
    bulk_threshold = _require_positive_int(
        payload.get("bulk_anomaly_threshold", DEFAULT_BULK_ANOMALY_THRESHOLD),
        "bulk_anomaly_threshold",
    )
    return WormAuditLogInput(
        schema_version=schema_version,
        sink_bucket=sink_bucket,
        retention_years=retention_years,
        prev_chain_hash=prev_chain_hash,
        events=events,
        bulk_anomaly_threshold=bulk_threshold,
    )
