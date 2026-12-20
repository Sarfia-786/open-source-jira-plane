"""Schema validation for R40-F57 incident-to-hotfix fast-track."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
VALID_SEVERITIES = ("P0", "P1", "P2", "P3")


@dataclass(frozen=True)
class IncidentFastTrackRequest:
    """Validated request payload for R40-F57 incident fast-track."""

    incident_id: str
    severity: str
    service_name: str
    summary: str
    freeze_window_active: bool
    severity_threshold: str
    schema_version: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_severity(value: Any, field_name: str) -> str:
    """Validate that a field is one of P0, P1, P2, or P3."""
    if not isinstance(value, str) or value not in VALID_SEVERITIES:
        allowed = "|".join(VALID_SEVERITIES)
        raise ValueError(f"{field_name} must be one of {allowed}")
    return value


def validate_incident_fasttrack_payload(
    payload: dict[str, Any],
) -> IncidentFastTrackRequest:
    """Validate raw R40-F57 payload into IncidentFastTrackRequest."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    incident_id = _require_non_empty_str(
        payload.get("incident_id"), "incident_id"
    )
    severity = _require_severity(payload.get("severity"), "severity")
    service_name = _require_non_empty_str(
        payload.get("service_name"), "service_name"
    )
    summary = _require_non_empty_str(payload.get("summary"), "summary")

    freeze_window_active = payload.get("freeze_window_active", False)
    if not isinstance(freeze_window_active, bool):
        raise ValueError("freeze_window_active must be a bool")

    severity_threshold = _require_severity(
        payload.get("severity_threshold", "P1"), "severity_threshold"
    )

    return IncidentFastTrackRequest(
        incident_id=incident_id,
        severity=severity,
        service_name=service_name,
        summary=summary,
        freeze_window_active=freeze_window_active,
        severity_threshold=severity_threshold,
        schema_version=schema_version,
    )
