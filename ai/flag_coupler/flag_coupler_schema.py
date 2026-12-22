"""Schema validation for R40-F55 feature flag issue coupler."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F55"
SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True)
class FlagCouplerRequest:
    """Validated payload for R40-F55 flag-to-issue coupling."""

    issue_id: str
    flag_key: str
    requested_issue_status: str
    rollout_pct: int
    days_at_full_rollout: int = 0
    webhook_signature_valid: bool = True
    schema_version: str = SCHEMA_VERSION
    webhook_signature: str | None = None


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string"
        raise ValueError(msg)
    return value.strip()


def _require_int(value: Any, field_name: str) -> int:
    """Validate that a field is an integer and not a boolean."""
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"{field_name} must be an integer"
        raise ValueError(msg)
    return value


def validate_flag_coupler_payload(
    payload: dict[str, Any],
) -> FlagCouplerRequest:
    """Validate raw input payload and return a FlagCouplerRequest."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = payload.get("schema_version", SCHEMA_VERSION)
    if schema_version != SCHEMA_VERSION:
        msg = f"schema_version must equal {SCHEMA_VERSION}"
        raise ValueError(msg)

    issue_id = _require_non_empty_str(payload.get("issue_id"), "issue_id")
    flag_key = _require_non_empty_str(payload.get("flag_key"), "flag_key")
    requested_status = _require_non_empty_str(
        payload.get("requested_issue_status"),
        "requested_issue_status",
    )

    rollout_pct = _require_int(payload.get("rollout_pct"), "rollout_pct")
    if rollout_pct < 0 or rollout_pct > 100:
        raise ValueError("rollout_pct must be between 0 and 100")

    days_raw = payload.get("days_at_full_rollout", 0)
    days_at_full = _require_int(days_raw, "days_at_full_rollout")
    if days_at_full < 0:
        raise ValueError("days_at_full_rollout must be >= 0")

    sig_valid = payload.get("webhook_signature_valid", True)
    if not isinstance(sig_valid, bool):
        raise ValueError("webhook_signature_valid must be a boolean")
    if not sig_valid:
        raise ValueError("webhook_signature_valid must be True")

    webhook_sig = payload.get("webhook_signature")
    if webhook_sig is not None and not isinstance(webhook_sig, str):
        raise ValueError("webhook_signature must be a string when provided")

    return FlagCouplerRequest(
        issue_id=issue_id,
        flag_key=flag_key,
        requested_issue_status=requested_status,
        rollout_pct=rollout_pct,
        days_at_full_rollout=days_at_full,
        webhook_signature_valid=sig_valid,
        schema_version=schema_version,
        webhook_signature=webhook_sig,
    )
