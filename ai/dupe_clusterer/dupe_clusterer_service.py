"""Core hybrid similarity clustering service for R40-F42."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from ai.dupe_clusterer.dupe_clusterer_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    DupeClustererRequest,
    IssueRecord,
)

SLA_THRESHOLD_MS = 5000.0
TOP_K_SUGGESTIONS = 3
_TOKEN_RE = re.compile(r"\w+")
_BM25_K1 = 1.2


def _compute_sha256(data: Any) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(canonical).hexdigest()


def _tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


def _jaccard_similarity(tokens_a: list[str], tokens_b: list[str]) -> float:
    set_a = set(tokens_a)
    set_b = set(tokens_b)
    if not set_a and not set_b:
        return 0.0
    union = set_a | set_b
    return len(set_a & set_b) / len(union)


def _bm25_overlap(tokens_a: list[str], tokens_b: list[str]) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    freq_a = Counter(tokens_a)
    freq_b = Counter(tokens_b)
    score = 0.0
    max_score = 0.0
    for token, q_count in freq_a.items():
        term_max = (q_count * (_BM25_K1 + 1.0)) / (q_count + _BM25_K1)
        max_score += term_max
        d_count = freq_b.get(token, 0)
        if d_count > 0:
            score += (d_count * (_BM25_K1 + 1.0)) / (d_count + _BM25_K1)
    if max_score == 0.0:
        return 0.0
    return min(1.0, score / max_score)


def _cosine_similarity(
    vec_a: tuple[float, ...], vec_b: tuple[float, ...]
) -> float:
    if len(vec_a) != len(vec_b):
        raise ValueError("embedding dimensions must match")
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    cosine = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, cosine))


def _compute_hybrid_score(
    source: IssueRecord, candidate: IssueRecord
) -> tuple[float, float, float | None]:
    source_tokens = _tokenize(f"{source.title} {source.body}")
    cand_tokens = _tokenize(f"{candidate.title} {candidate.body}")
    jaccard = _jaccard_similarity(source_tokens, cand_tokens)
    bm25 = _bm25_overlap(source_tokens, cand_tokens)
    lexical_score = 0.5 * jaccard + 0.5 * bm25

    if source.embedding is not None and candidate.embedding is not None:
        vec_score = _cosine_similarity(source.embedding, candidate.embedding)
        hybrid = 0.4 * lexical_score + 0.6 * vec_score
        return round(hybrid, 6), round(lexical_score, 6), round(vec_score, 6)

    return round(lexical_score, 6), round(lexical_score, 6), None


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    digest_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    event_id = _compute_sha256(
        {
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
            "event_type": EVENT_TYPE,
        }
    )
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:{tenant_id}:r40-f42",
        "type": EVENT_TYPE,
        "subject": FEATURE_ID,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "digestsha256": digest_sha256,
        "data": data,
    }


def cluster_duplicates(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: DupeClustererRequest,
) -> dict[str, Any]:
    """Rank top-3 soft-link duplicate candidates above threshold."""
    start_time = time.perf_counter()
    scored: list[dict[str, Any]] = []

    for candidate in request.candidates:
        if candidate.issue_id == request.source_issue.issue_id:
            continue
        score, lexical_score, vector_score = _compute_hybrid_score(
            request.source_issue, candidate
        )
        if score >= request.similarity_threshold:
            scored.append(
                {
                    "candidate_id": candidate.issue_id,
                    "title": candidate.title,
                    "score": score,
                    "lexical_score": lexical_score,
                    "vector_score": vector_score,
                    "link_type": "soft_link",
                }
            )

    scored.sort(
        key=lambda item: (
            -item["score"],
            -item["lexical_score"],
            item["candidate_id"],
        )
    )
    suggestions = scored[:TOP_K_SUGGESTIONS]
    cluster_count = 1 if suggestions else 0

    domain_payload: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "source_issue_id": request.source_issue.issue_id,
        "cluster_count": cluster_count,
        "suggestions": suggestions,
        "soft_link_only": True,
    }
    digest_sha256 = _compute_sha256(domain_payload)
    cloudevent = _build_cloudevent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        digest_sha256=digest_sha256,
        data=domain_payload,
    )

    measured_latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": measured_latency_ms <= SLA_THRESHOLD_MS,
        "measured_latency_ms": measured_latency_ms,
        "cluster_count": cluster_count,
        "suggestions": suggestions,
        "soft_link_only": True,
    }
