"""Validation schema for R40-F52 capacity burnout guardrail."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_CONSECUTIVE_HIGH_LOAD_SPRINTS = 1


@dataclass(frozen=True)
class CapacityGuardrailRequest:
    """Validated request payload for R40-F52 capacity evaluation."""

    sprint_id: str
    planned_points: float
    base_capacity_points: float
    ooo_deduction_points: float
    oncall_deduction_points: float
    manual_capacity_override: float | None
    consecutive_high_load_sprints: int
    schema_version: str


def _require_non_empty_str(name: str, value: Any) -> str:
    """Validate that value is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _require_number(
    name: str,
    value: Any,
    *,
    strictly_positive: bool = False,
) -> float:
    """Validate that value is a finite number meeting positivity rule."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite")
    if strictly_positive and numeric <= 0.0:
        raise ValueError(f"{name} must be greater than 0")
    if not strictly_positive and numeric < 0.0:
        raise ValueError(f"{name} must be greater than or equal to 0")
    return numeric


def _require_non_negative_int(name: str, value: Any) -> int:
    """Validate that value is an integer >= 0 and not a boolean."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if value < 0:
        raise ValueError(f"{name} must be greater than or equal to 0")
    return value


def validate_capacity_guardrail_payload(
    payload: dict[str, Any],
) -> CapacityGuardrailRequest:
    """Validate and normalize a raw R40-F52 payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    sprint_id = _require_non_empty_str(
        "sprint_id",
        payload.get("sprint_id"),
    )

    if "planned_points" not in payload:
        raise ValueError("planned_points is required")
    planned_points = _require_number(
        "planned_points",
        payload["planned_points"],
    )

    if "base_capacity_points" not in payload:
        raise ValueError("base_capacity_points is required")
    base_capacity_points = _require_number(
        "base_capacity_points",
        payload["base_capacity_points"],
        strictly_positive=True,
    )

    ooo_deduction_points = _require_number(
        "ooo_deduction_points",
        payload.get("ooo_deduction_points", 0.0),
    )
    oncall_deduction_points = _require_number(
        "oncall_deduction_points",
        payload.get("oncall_deduction_points", 0.0),
    )

    raw_override = payload.get("manual_capacity_override")
    manual_capacity_override: float | None = None
    if raw_override is not None:
        manual_capacity_override = _require_number(
            "manual_capacity_override",
            raw_override,
            strictly_positive=True,
        )

    consecutive_high_load_sprints = _require_non_negative_int(
        "consecutive_high_load_sprints",
        payload.get(
            "consecutive_high_load_sprints",
            DEFAULT_CONSECUTIVE_HIGH_LOAD_SPRINTS,
        ),
    )

    return CapacityGuardrailRequest(
        sprint_id=sprint_id,
        planned_points=planned_points,
        base_capacity_points=base_capacity_points,
        ooo_deduction_points=ooo_deduction_points,
        oncall_deduction_points=oncall_deduction_points,
        manual_capacity_override=manual_capacity_override,
        consecutive_high_load_sprints=consecutive_high_load_sprints,
        schema_version=schema_version,
    )
