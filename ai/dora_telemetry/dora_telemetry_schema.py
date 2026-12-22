"""Schema validation for R40-F60 DORA telemetry payloads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_PERIOD_DAYS = 30


@dataclass(frozen=True, slots=True)
class DeploymentRecord:
    """Validated deployment entry used for DORA metric computation."""

    deployment_id: str
    commit_sha: str
    branch_name: str | None
    lead_time_hours: float
    failed: bool
    mttr_hours: float | None


@dataclass(frozen=True, slots=True)
class DoraTelemetryRequest:
    """Validated request payload for R40-F60 DORA telemetry."""

    schema_version: str
    team_id: str
    period_days: int
    deployments: tuple[DeploymentRecord, ...]


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _parse_optional_branch(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("branch_name must be a string when provided")
    stripped = value.strip()
    return stripped if stripped else None


def _parse_non_negative_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")
    numeric = float(value)
    if numeric < 0.0:
        raise ValueError(f"{field_name} must be >= 0")
    return numeric


def _parse_deployment(item: Any, index: int) -> DeploymentRecord:
    if not isinstance(item, dict):
        raise ValueError(f"deployments[{index}] must be a mapping")
    deployment_id = _require_non_empty_str(
        item.get("id"), f"deployments[{index}].id"
    )
    commit_sha = _require_non_empty_str(
        item.get("commit_sha"), f"deployments[{index}].commit_sha"
    )
    branch_name = _parse_optional_branch(item.get("branch_name"))
    lead_time_hours = _parse_non_negative_float(
        item.get("lead_time_hours"),
        f"deployments[{index}].lead_time_hours",
    )
    failed_raw = item.get("failed", False)
    if not isinstance(failed_raw, bool):
        raise ValueError(f"deployments[{index}].failed must be a bool")
    mttr_raw = item.get("mttr_hours")
    mttr_hours: float | None
    if mttr_raw is None:
        mttr_hours = None
    else:
        mttr_hours = _parse_non_negative_float(
            mttr_raw, f"deployments[{index}].mttr_hours"
        )
    return DeploymentRecord(
        deployment_id=deployment_id,
        commit_sha=commit_sha,
        branch_name=branch_name,
        lead_time_hours=lead_time_hours,
        failed=failed_raw,
        mttr_hours=mttr_hours,
    )


def validate_dora_telemetry_payload(
    payload: dict[str, Any],
) -> DoraTelemetryRequest:
    """Validate and normalize an incoming R40-F60 telemetry payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a mapping")

    schema_version = payload.get("schema_version", SCHEMA_VERSION)
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal {SCHEMA_VERSION!r}")

    team_id = _require_non_empty_str(payload.get("team_id"), "team_id")

    period_raw = payload.get("period_days", DEFAULT_PERIOD_DAYS)
    if isinstance(period_raw, bool) or not isinstance(period_raw, int):
        raise ValueError("period_days must be an integer")
    if period_raw < 1:
        raise ValueError("period_days must be >= 1")

    deployments_raw = payload.get("deployments", [])
    if not isinstance(deployments_raw, list):
        raise ValueError("deployments must be a list")

    deployments = tuple(
        _parse_deployment(item, idx)
        for idx, item in enumerate(deployments_raw)
    )
    return DoraTelemetryRequest(
        schema_version=schema_version,
        team_id=team_id,
        period_days=period_raw,
        deployments=deployments,
    )
