"""Domain execution & real crypto service for R40-F80 (Autonomous Natural-Language AI Execution)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any

from .autonomous_nl_executor_schema import (
    validate_autonomous_nl_executor_input,
)


def _canonical_sha256(data: dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _sign_hmac_sha256(tenant_id: str, digest_hex: str) -> str:
    secret = os.environ.get("PLANE_R40_SIGNING_SECRET")
    if not secret:
        secret = hashlib.sha256(
            f"{tenant_id}:r40-f80".encode("utf-8")
        ).hexdigest()
    return hmac.new(
        secret.encode("utf-8"),
        digest_hex.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def execute_r40_f80(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    parsed = validate_autonomous_nl_executor_input(payload)
    processed: list[dict[str, Any]] = []
    flagged = 0
    total_score = 0.0
    for idx, item in enumerate(parsed.items):
        item_id = str(item.get("id") or f"item-{idx + 1}")
        score = float(item.get("score", 1.0))
        compliant = score >= parsed.threshold
        if not compliant:
            flagged += 1
        total_score += score
        entry_hash = _canonical_sha256(
            {"tenant_id": tenant_id, "item_id": item_id, "item": item}
        )
        processed.append(
            {
                "item_id": item_id,
                "score": round(score, 4),
                "compliant": compliant,
                "entry_sha256": entry_hash,
            }
        )
    avg_score = round(total_score / len(processed), 4)
    core = {
        "feature_id": "R40-F80",
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "subject_id": parsed.subject_id,
        "policy_mode": parsed.policy_mode,
        "item_count": len(processed),
        "flagged_count": flagged,
        "average_score": avg_score,
        "sla_met": flagged == 0,
        "processed_items": processed,
    }
    digest_sha256 = _canonical_sha256(core)
    signature_hmac = _sign_hmac_sha256(tenant_id, digest_sha256)
    return {
        **core,
        "digest_sha256": digest_sha256,
        "signature_hmac_sha256": signature_hmac,
    }
