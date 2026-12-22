"""Cycle rollover carryover taxonomy service (R40-F59)."""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from .cycle_rollover_schema import (
    SCHEMA_VERSION,
    VALID_REASON_CODES,
    validate_cycle_rollover_payload,
)

FEATURE_ID = "R40-F59"
EVENT_TYPE = "com.kestrel.r40.automated_cycle_rollover_carryover_taxonomy.v1"
EVENT_SOURCE = "urn:kestrel:layer2:cycle_rollover"
CHRONIC_THRESHOLD = 3
SLA_LIMIT_MS = 500.0


def _sha256_hex(payload: Any) -> str:
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _select_prefilled_reason(reason_counts: Mapping[str, int]) -> str:
    known_candidates = [
        (code, count)
        for code, count in reason_counts.items()
        if code != "unknown" and count > 0
    ]
    if not known_candidates:
        return "unknown"
    known_candidates.sort(key=lambda pair: (-pair[1], pair[0]))
    return known_candidates[0][0]


def analyze_cycle_rollover(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Aggregate blameless carryover taxonomy and chronic issue flags."""
    started_at = time.perf_counter()
    request = validate_cycle_rollover_payload(payload)

    counts = Counter(item.reason_code for item in request.carryover_items)
    reason_breakdown = {
        code: counts.get(code, 0) for code in VALID_REASON_CODES
    }
    chronic_carryover_ids = [
        item.issue_id
        for item in request.carryover_items
        if item.rollover_count >= CHRONIC_THRESHOLD
    ]
    prefilled_reason = _select_prefilled_reason(reason_breakdown)
    blameless_team_level = True

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "cycle_id": request.cycle_id,
        "reason_breakdown": reason_breakdown,
        "chronic_carryover_ids": chronic_carryover_ids,
        "prefilled_reason": prefilled_reason,
        "blameless_team_level": blameless_team_level,
    }
    digest_sha256 = _sha256_hex(digest_input)
    event_time = datetime.now(timezone.utc).isoformat()

    event_data = {
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "cycle_id": request.cycle_id,
        "reason_breakdown": reason_breakdown,
        "chronic_carryover_ids": chronic_carryover_ids,
        "prefilled_reason": prefilled_reason,
        "blameless_team_level": blameless_team_level,
        "digest_sha256": digest_sha256,
    }
    cloudevent = {
        "specversion": "1.0",
        "id": _sha256_hex(
            {
                "event_type": EVENT_TYPE,
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
            }
        )[:32],
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": request.cycle_id,
        "time": event_time,
        "datacontenttype": "application/json",
        "data": event_data,
    }

    measured_latency_ms = round(
        (time.perf_counter() - started_at) * 1000.0,
        3,
    )
    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": measured_latency_ms <= SLA_LIMIT_MS,
        "measured_latency_ms": measured_latency_ms,
        "cycle_id": request.cycle_id,
        "total_carryover_count": len(request.carryover_items),
        "reason_breakdown": reason_breakdown,
        "chronic_carryover_ids": chronic_carryover_ids,
        "blameless_team_level": blameless_team_level,
        "prefilled_reason": prefilled_reason,
    }
