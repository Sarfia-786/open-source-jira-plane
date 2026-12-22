"""Schema constants and strict payload validation for R40-F25."""

from __future__ import annotations

import math
import re
from typing import Any

FEATURE_ID = "R40-F25"
SCHEMA_VERSION = "contracts.telemetry.otel.v1"
EVENT_TYPE = "com.kestrel.r40.r16_feature_flags_controlled_rollout_sdk.v1"
ENTITY_TABLE = "open_source_jira_plane_experiment_assignments_f25"

FLAG_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")


def validate_feature_flag_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an R40-F25 feature flag evaluation payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    flag_key = payload.get("flag_key")
    if not isinstance(flag_key, str) or not FLAG_KEY_PATTERN.fullmatch(
        flag_key
    ):
        raise ValueError(
            "flag_key must be a non-empty string matching "
            "^[a-z0-9][a-z0-9._-]{1,63}$"
        )

    subject_id = payload.get("subject_id")
    if not isinstance(subject_id, str) or not subject_id.strip():
        raise ValueError("subject_id must be a non-empty string")

    raw_rollout = payload.get("rollout_pct", 50.0)
    if isinstance(raw_rollout, bool) or not isinstance(
        raw_rollout, (int, float)
    ):
        raise ValueError("rollout_pct must be a number between 0.0 and 100.0")
    rollout_pct = float(raw_rollout)
    if not math.isfinite(rollout_pct) or not (0.0 <= rollout_pct <= 100.0):
        raise ValueError("rollout_pct must be between 0.0 and 100.0")

    kill_switch = payload.get("kill_switch", False)
    if not isinstance(kill_switch, bool):
        raise ValueError("kill_switch must be a boolean")

    attributes = payload.get("attributes", {})
    if not isinstance(attributes, dict):
        raise ValueError("attributes must be a dictionary")
    for attr_key, attr_val in attributes.items():
        if not isinstance(attr_key, str):
            raise ValueError("attribute keys must be strings")
        if not isinstance(attr_val, (str, int, float, bool)):
            raise ValueError(
                f"attribute {attr_key!r} must be a string, number, or bool"
            )
        if isinstance(attr_val, float) and not math.isfinite(attr_val):
            raise ValueError(f"attribute {attr_key!r} must be finite")

    allowlist_subjects = payload.get("allowlist_subjects", [])
    if not isinstance(allowlist_subjects, list) or not all(
        isinstance(item, str) for item in allowlist_subjects
    ):
        raise ValueError("allowlist_subjects must be a list of strings")

    return {
        "flag_key": flag_key,
        "subject_id": subject_id,
        "rollout_pct": rollout_pct,
        "kill_switch": kill_switch,
        "attributes": dict(attributes),
        "allowlist_subjects": list(allowlist_subjects),
    }
