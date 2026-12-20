"""Schema validation for R40-F50 story-point cycle-time calibrator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F50"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.ai_story_point_cycle_time_calibrator.v1"
MAX_HISTORICAL_ITEMS = 10_000


@dataclass(frozen=True)
class HistoricalItem:
    """Single historical delivery record used for team calibration."""

    story_points: float
    actual_hours: float
    pr_loc: int


@dataclass(frozen=True)
class VelocityCalibrationRequest:
    """Validated calibration request scoped to a single team."""

    team_id: str
    historical_items: tuple[HistoricalItem, ...]
    individual_eval: bool
    schema_version: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_positive_number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a positive number")
    result = float(value)
    if result <= 0.0:
        raise ValueError(f"{field_name} must be greater than zero")
    return result


def _require_positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be a positive integer")
    if value <= 0:
        raise ValueError(f"{field_name} must be greater than zero")
    return value


def _validate_item(raw: Any, index: int) -> HistoricalItem:
    if not isinstance(raw, dict):
        raise ValueError(f"historical_items[{index}] must be a mapping")
    story_points = _require_positive_number(
        raw.get("story_points"),
        f"historical_items[{index}].story_points",
    )
    actual_hours = _require_positive_number(
        raw.get("actual_hours"),
        f"historical_items[{index}].actual_hours",
    )
    pr_loc = _require_positive_int(
        raw.get("pr_loc"),
        f"historical_items[{index}].pr_loc",
    )
    return HistoricalItem(
        story_points=story_points,
        actual_hours=actual_hours,
        pr_loc=pr_loc,
    )


def validate_calibration_payload(
    payload: dict[str, Any],
) -> VelocityCalibrationRequest:
    """Validate and normalize an R40-F50 calibration payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal {SCHEMA_VERSION!r}")

    individual_eval = payload.get("individual_eval", False)
    if not isinstance(individual_eval, bool):
        raise ValueError("individual_eval must be a boolean")
    if individual_eval:
        raise ValueError(
            "individual_eval must be False: IC evaluation is forbidden"
        )

    team_id = _require_non_empty_str(payload.get("team_id"), "team_id")

    raw_items = payload.get("historical_items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("historical_items must be a non-empty list")
    if len(raw_items) > MAX_HISTORICAL_ITEMS:
        raise ValueError(
            f"historical_items exceeds max size of {MAX_HISTORICAL_ITEMS}"
        )

    items = tuple(
        _validate_item(entry, idx) for idx, entry in enumerate(raw_items)
    )
    return VelocityCalibrationRequest(
        team_id=team_id,
        historical_items=items,
        individual_eval=False,
        schema_version=SCHEMA_VERSION,
    )
