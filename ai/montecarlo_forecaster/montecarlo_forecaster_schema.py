"""Validation schema for R40-F51 Monte Carlo sprint forecaster."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_TEAM_SIZE = 5
DEFAULT_SIMULATION_RUNS = 1000
MIN_SIMULATION_RUNS = 100
MAX_SIMULATION_RUNS = 10000


@dataclass(frozen=True)
class MonteCarloForecastRequest:
    """Validated request payload for R40-F51 forecasting."""

    remaining_items: int
    historical_throughputs: tuple[float, ...]
    team_size: int
    simulation_runs: int
    schema_version: str


def _require_int(name: str, value: Any) -> int:
    """Validate that value is an integer and not a boolean."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def _require_positive_number(name: str, value: Any) -> float:
    """Validate that value is a finite positive int or float."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a positive number")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0.0:
        raise ValueError(f"{name} must be a finite number greater than 0")
    return numeric


def validate_montecarlo_payload(
    payload: dict[str, Any],
) -> MonteCarloForecastRequest:
    """Validate and normalize a raw R40-F51 payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    if "remaining_items" not in payload:
        raise ValueError("remaining_items is required")
    remaining_items = _require_int(
        "remaining_items",
        payload["remaining_items"],
    )
    if remaining_items <= 0:
        raise ValueError("remaining_items must be greater than 0")

    raw_throughputs = payload.get("historical_throughputs")
    if not isinstance(raw_throughputs, list):
        raise ValueError("historical_throughputs must be a list")

    throughputs = tuple(
        _require_positive_number(
            f"historical_throughputs[{idx}]",
            item,
        )
        for idx, item in enumerate(raw_throughputs)
    )

    team_size = _require_int(
        "team_size",
        payload.get("team_size", DEFAULT_TEAM_SIZE),
    )
    if team_size < 1:
        raise ValueError("team_size must be at least 1")

    simulation_runs = _require_int(
        "simulation_runs",
        payload.get("simulation_runs", DEFAULT_SIMULATION_RUNS),
    )
    if not (MIN_SIMULATION_RUNS <= simulation_runs <= MAX_SIMULATION_RUNS):
        raise ValueError(
            f"simulation_runs must be between "
            f"{MIN_SIMULATION_RUNS} and {MAX_SIMULATION_RUNS}"
        )

    return MonteCarloForecastRequest(
        remaining_items=remaining_items,
        historical_throughputs=throughputs,
        team_size=team_size,
        simulation_runs=simulation_runs,
        schema_version=schema_version,
    )
