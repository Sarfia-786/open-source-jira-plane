"""R40-F10 schema: R38 Unified AI Router & DLP Guardrails (contracts.ai.router.openai.v1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F10"
SCHEMA_VERSION = "contracts.ai.router.openai.v1"
EVENT_TYPE = "com.kestrel.r40.r38_unified_ai_router_dlp_guardrails.v1"

ALLOWED_DLP_ACTIONS = frozenset({"redact", "block", "audit_only"})


@dataclass(frozen=True)
class ModelCandidate:
    model_id: str
    cost_per_1k_usd: float
    p95_latency_ms: float
    quality_score: float
    provider: str = "managed"


@dataclass(frozen=True)
class AIRouterRequest:
    schema_version: str
    prompt: str
    candidates: tuple[ModelCandidate, ...]
    max_cost_per_1k_usd: float
    max_latency_ms: float
    dlp_action: str = "redact"
    budget_tokens: int = 8192
    byok_fallback_model: str = "local-deterministic-fallback"
    trace_id: str = ""
    messages: tuple[dict[str, str], ...] = ()


def validate_ai_router_payload(payload: dict[str, Any]) -> AIRouterRequest:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")

    schema_version = str(payload.get("schema_version", "")).strip()
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be '{SCHEMA_VERSION}', got '{schema_version}'."
        )

    raw_messages = payload.get("messages")
    messages: list[dict[str, str]] = []
    if raw_messages is not None:
        if not isinstance(raw_messages, list) or not raw_messages:
            raise ValueError(
                "messages must be a non-empty list when provided."
            )
        for idx, msg in enumerate(raw_messages):
            if not isinstance(msg, dict):
                raise ValueError(f"messages[{idx}] must be an object.")
            role = str(msg.get("role", "user")).strip() or "user"
            content = str(msg.get("content", "")).strip()
            if not content:
                raise ValueError(f"messages[{idx}].content is required.")
            messages.append({"role": role, "content": content})

    prompt = str(payload.get("prompt", "")).strip()
    if not prompt and messages:
        prompt = "\n".join(m["content"] for m in messages)
    if not prompt or len(prompt) > 32768:
        raise ValueError(
            "prompt (or messages) must be non-empty (<= 32768 chars)."
        )

    dlp_action = str(payload.get("dlp_action", "redact")).strip().lower()
    if dlp_action not in ALLOWED_DLP_ACTIONS:
        raise ValueError(
            f"dlp_action must be one of {sorted(ALLOWED_DLP_ACTIONS)}."
        )

    budget_tokens = int(payload.get("budget_tokens", 8192))
    if budget_tokens < 1 or budget_tokens > 1_000_000:
        raise ValueError("budget_tokens must be between 1 and 1000000.")

    raw_candidates = payload.get("candidates")
    if not isinstance(raw_candidates, list) or not raw_candidates:
        raise ValueError("candidates must be a non-empty list.")

    candidates: list[ModelCandidate] = []
    for idx, cand in enumerate(raw_candidates):
        if not isinstance(cand, dict):
            raise ValueError(f"candidates[{idx}] must be an object.")
        model_id = str(cand.get("model_id", "")).strip()
        if not model_id:
            raise ValueError(f"candidates[{idx}].model_id is required.")
        cost = float(cand.get("cost_per_1k_usd", 0.0))
        latency = float(cand.get("p95_latency_ms", 0.0))
        quality = float(cand.get("quality_score", 0.0))
        if cost < 0 or latency <= 0 or not (0.0 <= quality <= 1.0):
            raise ValueError(
                f"candidates[{idx}] must have cost>=0, latency>0, quality in [0,1]."
            )
        provider = str(cand.get("provider", "managed")).strip() or "managed"
        candidates.append(
            ModelCandidate(
                model_id=model_id,
                cost_per_1k_usd=cost,
                p95_latency_ms=latency,
                quality_score=quality,
                provider=provider,
            )
        )

    max_cost = float(payload.get("max_cost_per_1k_usd", 0.05))
    max_latency = float(payload.get("max_latency_ms", 1500.0))
    if max_cost < 0 or max_latency <= 0:
        raise ValueError("max_cost_per_1k_usd >= 0 and max_latency_ms > 0.")

    byok_fallback = (
        str(
            payload.get("byok_fallback_model", "local-deterministic-fallback")
        ).strip()
        or "local-deterministic-fallback"
    )
    trace_id = str(payload.get("trace_id", "")).strip()

    return AIRouterRequest(
        schema_version=schema_version,
        prompt=prompt,
        candidates=tuple(candidates),
        max_cost_per_1k_usd=max_cost,
        max_latency_ms=max_latency,
        dlp_action=dlp_action,
        budget_tokens=budget_tokens,
        byok_fallback_model=byok_fallback,
        trace_id=trace_id,
        messages=tuple(messages),
    )
