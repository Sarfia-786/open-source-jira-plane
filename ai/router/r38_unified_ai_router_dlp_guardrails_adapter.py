"""R40-F10 adapter: Production DLP guardrails (Luhn CC, PEM, JWT, AWS, API keys) + Pareto router."""

from __future__ import annotations

import hashlib
import re
from typing import Any


class DLPPolicyBlockedError(PermissionError):
    """Raised when dlp_action='block' detects prohibited sensitive data."""

    def __init__(self, message: str, rules: list[str]) -> None:
        super().__init__(message)
        self.rules = rules


_DLP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
    ),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "jwt_token",
        re.compile(
            r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
        ),
    ),
    ("api_key", re.compile(r"\b(?:sk|ghp|AIza)[A-Za-z0-9_-]{12,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
)

_CC_CANDIDATE_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")


def _passes_luhn(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse = digits[::-1]
    for idx, ch in enumerate(reverse):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _fingerprint(secret_value: str) -> str:
    return hashlib.sha256(secret_value.encode("utf-8")).hexdigest()[:16]


def redact_dlp(text: str, *, dlp_action: str = "redact") -> dict[str, Any]:
    """Scan and optionally redact or block PII/secrets with SHA-256 audit fingerprints."""
    redacted = text
    findings: list[str] = []
    fingerprints: list[str] = []
    total_matches = 0

    for label, pattern in _DLP_PATTERNS:
        matches = pattern.findall(redacted)
        if matches:
            count = len(matches)
            total_matches += count
            findings.append(f"{label}:{count}")
            for m in matches:
                fingerprints.append(f"{label}:{_fingerprint(str(m))}")
            if dlp_action == "redact":
                redacted = pattern.sub(f"[REDACTED_{label.upper()}]", redacted)

    # Luhn-validated credit card scan (prevents false positives on arbitrary numbers)
    cc_hits: list[str] = []

    def _cc_repl(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"[ -]", "", raw)
        if _passes_luhn(digits):
            cc_hits.append(digits)
            if dlp_action == "redact":
                return "[REDACTED_CREDIT_CARD]"
        return raw

    redacted = _CC_CANDIDATE_RE.sub(_cc_repl, redacted)
    if cc_hits:
        total_matches += len(cc_hits)
        findings.append(f"credit_card:{len(cc_hits)}")
        for digits in cc_hits:
            fingerprints.append(f"credit_card:{_fingerprint(digits)}")

    if dlp_action == "block" and total_matches > 0:
        raise DLPPolicyBlockedError(
            f"DLP block policy triggered by rules: {', '.join(findings)}",
            rules=findings,
        )

    return {
        "sanitized_prompt": redacted if dlp_action == "redact" else text,
        "dlp_action_applied": dlp_action,
        "redaction_count": total_matches,
        "redaction_rules_triggered": findings,
        "redaction_fingerprints": fingerprints,
    }


def estimate_token_usage(text: str) -> int:
    """Deterministic token estimate (chars / 4, minimum 1)."""
    return max(1, (len(text) + 3) // 4)


def select_pareto_model(
    *,
    candidates: tuple[Any, ...],
    max_cost_per_1k_usd: float,
    max_latency_ms: float,
    degraded_mode: bool = False,
    byok_fallback_model: str = "local-deterministic-fallback",
) -> dict[str, Any]:
    """Select Pareto-optimal model with [SES-2] deterministic BYOK/local fallback."""
    if degraded_mode:
        return {
            "selected_model": byok_fallback_model,
            "degraded_fallback_used": True,
            "fallback_reason": "ses2_circuit_open_or_router_degraded",
            "cost_per_1k_usd": 0.0,
            "p95_latency_ms": 5.0,
            "quality_score": 0.75,
            "pareto_frontier": [byok_fallback_model],
        }

    feasible = [
        c
        for c in candidates
        if c.cost_per_1k_usd <= max_cost_per_1k_usd
        and c.p95_latency_ms <= max_latency_ms
    ]
    if not feasible:
        fallback = min(
            candidates, key=lambda c: (c.cost_per_1k_usd, c.p95_latency_ms)
        )
        return {
            "selected_model": fallback.model_id,
            "degraded_fallback_used": True,
            "fallback_reason": "no_candidate_within_cost_latency_sla",
            "cost_per_1k_usd": fallback.cost_per_1k_usd,
            "p95_latency_ms": fallback.p95_latency_ms,
            "quality_score": fallback.quality_score,
            "pareto_frontier": [fallback.model_id],
        }

    frontier = []
    for a in feasible:
        dominated = any(
            (
                b.quality_score >= a.quality_score
                and b.cost_per_1k_usd <= a.cost_per_1k_usd
                and b.p95_latency_ms <= a.p95_latency_ms
                and (
                    b.quality_score > a.quality_score
                    or b.cost_per_1k_usd < a.cost_per_1k_usd
                    or b.p95_latency_ms < a.p95_latency_ms
                )
            )
            for b in feasible
        )
        if not dominated:
            frontier.append(a)

    best = max(
        frontier,
        key=lambda c: (c.quality_score, -c.cost_per_1k_usd, -c.p95_latency_ms),
    )
    return {
        "selected_model": best.model_id,
        "degraded_fallback_used": False,
        "fallback_reason": "",
        "cost_per_1k_usd": best.cost_per_1k_usd,
        "p95_latency_ms": best.p95_latency_ms,
        "quality_score": best.quality_score,
        "pareto_frontier": sorted(c.model_id for c in frontier),
    }
