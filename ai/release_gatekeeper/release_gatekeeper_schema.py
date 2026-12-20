"""Input schema validation for R40-F53 release gatekeeper."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True)
class ReleaseGatekeeperRequest:
    """Validated payload for release gate evaluation."""

    schema_version: str
    release_tag: str
    ci_passed: bool
    security_scan_passed: bool
    qa_signoff: bool
    freeze_window_active: bool = False
    break_glass_audit_reason: str | None = None
    approver_id: str | None = None


def _require_bool(payload: Mapping[str, Any], field_name: str) -> bool:
    """Extract and validate a required boolean field."""
    if field_name not in payload:
        raise ValueError(f"Missing required field: {field_name}")
    value = payload[field_name]
    if not isinstance(value, bool):
        raise ValueError(f"Field '{field_name}' must be a boolean")
    return value


def _optional_bool(
    payload: Mapping[str, Any],
    field_name: str,
    default: bool,
) -> bool:
    """Extract and validate an optional boolean field."""
    if field_name not in payload or payload[field_name] is None:
        return default
    value = payload[field_name]
    if not isinstance(value, bool):
        raise ValueError(f"Field '{field_name}' must be a boolean")
    return value


def _require_non_empty_str(
    payload: Mapping[str, Any],
    field_name: str,
) -> str:
    """Extract and validate a required non-empty string field."""
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{field_name}' must be a non-empty string")
    return value.strip()


def _optional_str(
    payload: Mapping[str, Any],
    field_name: str,
) -> str | None:
    """Extract and validate an optional string field."""
    value = payload.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"Field '{field_name}' must be a string or None")
    stripped = value.strip()
    return stripped if stripped else None


def parse_release_gatekeeper_request(
    payload: Mapping[str, Any],
) -> ReleaseGatekeeperRequest:
    """Validate and parse a raw release gatekeeper payload."""
    if not isinstance(payload, Mapping):
        raise ValueError("Payload must be a mapping")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    return ReleaseGatekeeperRequest(
        schema_version=schema_version,
        release_tag=_require_non_empty_str(payload, "release_tag"),
        ci_passed=_require_bool(payload, "ci_passed"),
        security_scan_passed=_require_bool(payload, "security_scan_passed"),
        qa_signoff=_require_bool(payload, "qa_signoff"),
        freeze_window_active=_optional_bool(
            payload,
            "freeze_window_active",
            False,
        ),
        break_glass_audit_reason=_optional_str(
            payload,
            "break_glass_audit_reason",
        ),
        approver_id=_optional_str(payload, "approver_id"),
    )
