"""Deterministic sticky bucketing and evaluation adapter for R40-F25."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_bucket_bps(
    *,
    tenant_id: str,
    flag_key: str,
    subject_id: str,
) -> int:
    """Compute a deterministic SHA-256 bucket in basis points (0..9999)."""
    seed = f"{tenant_id}:{flag_key}:{subject_id}".encode("utf-8")
    digest = hashlib.sha256(seed).hexdigest()
    return int(digest[:8], 16) % 10000


def compute_payload_hash(payload: dict[str, Any]) -> str:
    """Return the SHA-256 hex digest of a canonical JSON payload."""
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def evaluate_flag_decision(
    *,
    bucket_bps: int,
    rollout_pct: float,
    subject_id: str,
    kill_switch: bool,
    allowlist_subjects: list[str],
    degraded_mode: bool,
) -> dict[str, Any]:
    """Evaluate feature flag decision using strict safety precedence."""
    if degraded_mode:
        enabled = False
        reason = "ses2_fail_safe_default_off"
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_fail_safe_default_off"
    elif kill_switch:
        enabled = False
        reason = "kill_switch_active"
        degraded_fallback_used = False
        fallback_reason = None
    elif subject_id in allowlist_subjects:
        enabled = True
        reason = "allowlist_override"
        degraded_fallback_used = False
        fallback_reason = None
    elif bucket_bps < int(round(rollout_pct * 100)):
        enabled = True
        reason = "sticky_bucket_included"
        degraded_fallback_used = False
        fallback_reason = None
    else:
        enabled = False
        reason = "sticky_bucket_excluded"
        degraded_fallback_used = False
        fallback_reason = None

    return {
        "enabled": enabled,
        "variant": "on" if enabled else "off",
        "reason": reason,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
    }
