"""Schema validation for cycle rollover taxonomy (R40-F59)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
VALID_REASON_CODES: tuple[str, ...] = (
    "scope_added",
    "blocked_external",
    "underestimated",
    "unplanned_bug",
    "capacity_ooo",
    "unknown",
)
VALID_REASON_SET = frozenset(VALID_REASON_CODES)


@dataclass(frozen=True)
class CarryoverItem:
    """Validated carryover issue record for cycle rollover."""

    issue_id: str
    reason_code: str
    rollover_count: int


@dataclass(frozen=True)
class CycleRolloverRequest:
    """Validated input request for the R40-F59 taxonomy service."""

    schema_version: str
    cycle_id: str
    carryover_items: tuple[CarryoverItem, ...]


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def validate_cycle_rollover_payload(
    payload: Mapping[str, Any],
) -> CycleRolloverRequest:
    """Validate and normalize an R40-F59 request payload."""
    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    cycle_id = _require_non_empty_str(payload.get("cycle_id"), "cycle_id")

    raw_items = payload.get("carryover_items")
    if not isinstance(raw_items, list):
        msg = "carryover_items must be a list."
        raise ValueError(msg)

    items: list[CarryoverItem] = []
    for index, raw_item in enumerate(raw_items):
        if not isinstance(raw_item, Mapping):
            msg = f"carryover_items[{index}] must be a mapping."
            raise ValueError(msg)
        issue_id = _require_non_empty_str(
            raw_item.get("issue_id"),
            f"carryover_items[{index}].issue_id",
        )
        reason_code = _require_non_empty_str(
            raw_item.get("reason_code"),
            f"carryover_items[{index}].reason_code",
        )
        if reason_code not in VALID_REASON_SET:
            msg = (
                f"carryover_items[{index}].reason_code "
                f"'{reason_code}' is invalid."
            )
            raise ValueError(msg)

        rollover_count = raw_item.get("rollover_count")
        if isinstance(rollover_count, bool) or not isinstance(
            rollover_count,
            int,
        ):
            msg = f"carryover_items[{index}].rollover_count must be an int."
            raise ValueError(msg)
        if rollover_count < 0:
            msg = f"carryover_items[{index}].rollover_count must be >= 0."
            raise ValueError(msg)

        items.append(
            CarryoverItem(
                issue_id=issue_id,
                reason_code=reason_code,
                rollover_count=rollover_count,
            )
        )

    return CycleRolloverRequest(
        schema_version=schema_version,
        cycle_id=cycle_id,
        carryover_items=tuple(items),
    )
