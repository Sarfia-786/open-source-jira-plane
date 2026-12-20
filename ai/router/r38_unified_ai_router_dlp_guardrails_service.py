"""R40-F10 service: R38 Unified AI Router & DLP Guardrails."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

from ai.router.r38_unified_ai_router_dlp_guardrails_adapter import (
    DLPPolicyBlockedError,
    estimate_token_usage,
    redact_dlp,
    select_pareto_model,
)
from ai.router.r38_unified_ai_router_dlp_guardrails_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_ai_router_payload,
)

__all__ = [
    "DLPPolicyBlockedError",
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "execute_ai_router_dlp",
]


def execute_ai_router_dlp(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    req = validate_ai_router_payload(payload)
    dlp = redact_dlp(req.prompt, dlp_action=req.dlp_action)
    tokens_consumed = estimate_token_usage(dlp["sanitized_prompt"])
    if tokens_consumed > req.budget_tokens:
        raise ValueError(
            f"Estimated token usage ({tokens_consumed}) exceeds budget_tokens ({req.budget_tokens})."
        )

    routing = select_pareto_model(
        candidates=req.candidates,
        max_cost_per_1k_usd=req.max_cost_per_1k_usd,
        max_latency_ms=req.max_latency_ms,
        degraded_mode=degraded_mode,
        byok_fallback_model=req.byok_fallback_model,
    )
    router_overhead_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    payload_hash = compute_payload_hash(payload)
    status_label = (
        "DEGRADED_FALLBACK"
        if routing["degraded_fallback_used"]
        else "COMPLETED"
    )
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status=status_label,
        payload_hash=payload_hash,
        step_index=version,
    )
    trace_id = (
        req.trace_id
        or hashlib.sha256(
            f"{tenant_id}:{idempotency_key}:{version}".encode("utf-8")
        ).hexdigest()[:32]
    )
    span_id = hashlib.sha256(
        f"span:{trace_id}:{routing['selected_model']}".encode("utf-8")
    ).hexdigest()[:16]

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "selected_model": routing["selected_model"],
        "pareto_frontier": routing["pareto_frontier"],
        "degraded_fallback_used": routing["degraded_fallback_used"],
        "fallback_reason": routing.get("fallback_reason", ""),
        "sanitized_prompt": dlp["sanitized_prompt"],
        "dlp_action_applied": dlp["dlp_action_applied"],
        "redaction_count": dlp["redaction_count"],
        "redaction_rules_triggered": dlp["redaction_rules_triggered"],
        "redaction_fingerprints": dlp["redaction_fingerprints"],
        "tokens_consumed": tokens_consumed,
        "budget_tokens": req.budget_tokens,
        "router_overhead_ms": router_overhead_ms,
        "otel_span": {
            "trace_id": trace_id,
            "span_id": span_id,
            "service": "r38-unified-ai-router",
            "sla_under_10ms": router_overhead_ms < 10.0,
        },
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
