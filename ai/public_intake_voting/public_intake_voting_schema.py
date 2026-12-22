"""Schema validation for R40-F69 (Public Intake Portal & Deduplicated Feature Voting)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

EXPECTED_SCHEMA_VERSION = "internal.core.v1"


@dataclass(frozen=True)
class PublicIntakeVotingInput:
    schema_version: str
    subject_id: str
    items: tuple[dict[str, Any], ...]
    policy_mode: str
    threshold: float


def validate_public_intake_voting_input(
    payload: dict[str, Any],
) -> PublicIntakeVotingInput:
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object.")
    schema_ver = str(payload.get("schema_version") or "").strip()
    if schema_ver != EXPECTED_SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: {schema_ver!r}.")
    subject_id = str(payload.get("subject_id") or "").strip()
    if not subject_id:
        raise ValueError("subject_id must be a non-empty string.")
    raw_items = payload.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("items must be a non-empty list.")
    items: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            raise ValueError(f"items[{idx}] must be an object.")
        items.append(dict(entry))
    policy_mode = str(payload.get("policy_mode") or "strict").strip()
    if policy_mode not in {"strict", "balanced", "audit_only"}:
        raise ValueError(f"Invalid policy_mode: {policy_mode!r}.")
    raw_threshold = payload.get("threshold", 0.8)
    if isinstance(raw_threshold, bool) or not isinstance(
        raw_threshold, (int, float)
    ):
        raise ValueError("threshold must be numeric.")
    threshold = float(raw_threshold)
    if threshold < 0.0:
        raise ValueError("threshold must be non-negative.")
    return PublicIntakeVotingInput(
        schema_version=schema_ver,
        subject_id=subject_id,
        items=tuple(items),
        policy_mode=policy_mode,
        threshold=threshold,
    )
