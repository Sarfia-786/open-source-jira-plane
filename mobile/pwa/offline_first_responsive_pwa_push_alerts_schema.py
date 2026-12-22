"""Schema validation for R40-F34 offline-first PWA and push alerts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F34"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.offline_first_responsive_pwa_push_alerts.v1"
SLA_LIGHTHOUSE_SCORE = 95

DEFAULT_PUSH_ENABLED = True
DEFAULT_LIGHTHOUSE_SCORE = 98
VALID_MUTATION_OPS: frozenset[str] = frozenset({"create", "delete", "update"})


def _is_strict_int(value: Any) -> bool:
    """Return True if value is an int and not a boolean."""
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class QueuedMutation:
    """Validated offline mutation entry."""

    op: str
    entity_id: str
    seq: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize the mutation entry to a plain dictionary."""
        return {
            "op": self.op,
            "entity_id": self.entity_id,
            "seq": self.seq,
        }


@dataclass(frozen=True)
class OfflineFirstPwaRequest:
    """Validated payload for R40-F34 offline sync and push evaluation."""

    device_id: str
    sync_cursor: int
    queued_mutations: tuple[QueuedMutation, ...]
    push_enabled: bool
    lighthouse_pwa_score: int


def _validate_mutation(item: Any, index: int) -> QueuedMutation:
    """Validate a single queued mutation dict."""
    if not isinstance(item, dict):
        raise ValueError(f"queued_mutations[{index}] must be a dictionary")

    raw_op = item.get("op")
    if not isinstance(raw_op, str):
        raise ValueError(f"queued_mutations[{index}].op must be a string")
    op = raw_op.strip().lower()
    if op not in VALID_MUTATION_OPS:
        raise ValueError(
            f"queued_mutations[{index}].op must be create, update, or delete"
        )

    raw_entity_id = item.get("entity_id")
    if not isinstance(raw_entity_id, str) or not raw_entity_id.strip():
        raise ValueError(
            f"queued_mutations[{index}].entity_id must be a non-empty string"
        )
    entity_id = raw_entity_id.strip()

    raw_seq = item.get("seq")
    if not _is_strict_int(raw_seq) or raw_seq < 0:
        raise ValueError(
            f"queued_mutations[{index}].seq must be a non-negative integer"
        )

    return QueuedMutation(op=op, entity_id=entity_id, seq=raw_seq)


def validate_pwa_payload(payload: dict[str, Any]) -> OfflineFirstPwaRequest:
    """Validate an incoming R40-F34 payload dict or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    raw_device_id = payload.get("device_id")
    if not isinstance(raw_device_id, str) or not raw_device_id.strip():
        raise ValueError("device_id must be a non-empty string")
    device_id = raw_device_id.strip()

    raw_cursor = payload.get("sync_cursor")
    if not _is_strict_int(raw_cursor) or raw_cursor < 0:
        raise ValueError("sync_cursor must be an integer >= 0")

    raw_mutations = payload.get("queued_mutations")
    if not isinstance(raw_mutations, list):
        raise ValueError("queued_mutations must be a list of dictionaries")
    mutations = tuple(
        _validate_mutation(item, idx) for idx, item in enumerate(raw_mutations)
    )

    raw_push = payload.get("push_enabled", DEFAULT_PUSH_ENABLED)
    if not isinstance(raw_push, bool):
        raise ValueError("push_enabled must be a boolean")

    raw_score = payload.get("lighthouse_pwa_score", DEFAULT_LIGHTHOUSE_SCORE)
    if not _is_strict_int(raw_score) or not (0 <= raw_score <= 100):
        raise ValueError(
            "lighthouse_pwa_score must be an integer between 0 and 100"
        )

    return OfflineFirstPwaRequest(
        device_id=device_id,
        sync_cursor=raw_cursor,
        queued_mutations=mutations,
        push_enabled=raw_push,
        lighthouse_pwa_score=raw_score,
    )
