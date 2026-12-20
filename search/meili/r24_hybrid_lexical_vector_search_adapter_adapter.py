"""Adapter for R40-F14 R22 ACL pre-filter, BM25, SQ8 ANN, and RRF fusion."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from search.meili.r24_hybrid_lexical_vector_search_adapter_schema import (
    SearchDocumentInput,
)

BM25_K1 = 1.5
BM25_B = 0.75
SQ8_MAX_INT = 127
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class PreFilterResult:
    """Result of strict R22 tenant and permission bitmask pre-filtering."""

    authorized_docs: tuple[SearchDocumentInput, ...]
    filtered_out_count: int
    bitmap_excluded_count: int


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric terms."""
    return TOKEN_PATTERN.findall(text.lower())


def prefilter_authorized_documents(
    *,
    tenant_id: str,
    required_permission_mask: int,
    documents: tuple[SearchDocumentInput, ...],
) -> PreFilterResult:
    """Enforce strict R22 tenant and permission bitmask filter pre-scoring."""
    authorized: list[SearchDocumentInput] = []
    filtered_out_count = 0
    bitmap_excluded_count = 0

    for doc in documents:
        if tenant_id not in doc.allowed_tenants:
            filtered_out_count += 1
            continue
        has_perm = (
            doc.permission_bitmask & required_permission_mask
        ) == required_permission_mask
        if not has_perm:
            filtered_out_count += 1
            bitmap_excluded_count += 1
            continue
        authorized.append(doc)

    return PreFilterResult(
        authorized_docs=tuple(authorized),
        filtered_out_count=filtered_out_count,
        bitmap_excluded_count=bitmap_excluded_count,
    )


def score_bm25(
    query: str,
    documents: tuple[SearchDocumentInput, ...],
    k1: float = BM25_K1,
    b: float = BM25_B,
) -> dict[str, float]:
    """Compute BM25 lexical scores (k1=1.5, b=0.75) over title + body."""
    if not documents:
        return {}
    query_terms = tokenize(query)
    if not query_terms:
        return {doc.doc_id: 0.0 for doc in documents}

    doc_tokens: dict[str, list[str]] = {}
    doc_freqs: Counter[str] = Counter()
    total_len = 0

    for doc in documents:
        tokens = tokenize(f"{doc.title} {doc.body}")
        doc_tokens[doc.doc_id] = tokens
        total_len += len(tokens)
        for term in set(tokens):
            doc_freqs[term] += 1

    corpus_size = len(documents)
    avgdl = (total_len / corpus_size) if corpus_size > 0 else 0.0
    if avgdl <= 0.0:
        return {doc.doc_id: 0.0 for doc in documents}

    scores: dict[str, float] = {}
    for doc in documents:
        tokens = doc_tokens[doc.doc_id]
        dl = len(tokens)
        tf_counts = Counter(tokens)
        score = 0.0
        for term in query_terms:
            tf = tf_counts.get(term, 0)
            if tf <= 0:
                continue
            df = doc_freqs.get(term, 0)
            idf = math.log((corpus_size - df + 0.5) / (df + 0.5) + 1.0)
            denom = tf + k1 * (1.0 - b + b * (dl / avgdl))
            score += idf * (tf * (k1 + 1.0)) / denom
        scores[doc.doc_id] = score
    return scores


def quantize_vector_sq8(vector: tuple[float, ...]) -> tuple[int, ...]:
    """Symmetric 8-bit scalar quantization into [-127, 127]."""
    max_abs = max((abs(v) for v in vector), default=0.0)
    if max_abs == 0.0:
        return tuple(0 for _ in vector)
    scale = max_abs / SQ8_MAX_INT
    return tuple(
        max(-SQ8_MAX_INT, min(SQ8_MAX_INT, int(round(v / scale))))
        for v in vector
    )


def cosine_similarity_sq8(
    vec_a: tuple[int, ...],
    vec_b: tuple[int, ...],
) -> float:
    """Compute cosine similarity between two 8-bit quantized vectors."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def score_quantized_ann(
    query_vector: tuple[float, ...] | None,
    documents: tuple[SearchDocumentInput, ...],
) -> dict[str, float]:
    """Compute 8-bit scalar-quantized cosine similarity for matching dims."""
    if query_vector is None or not documents:
        return {}
    q_query = quantize_vector_sq8(query_vector)
    dim = len(query_vector)
    scores: dict[str, float] = {}
    for doc in documents:
        if doc.embedding is None or len(doc.embedding) != dim:
            continue
        q_doc = quantize_vector_sq8(doc.embedding)
        scores[doc.doc_id] = cosine_similarity_sq8(q_query, q_doc)
    return scores


def fuse_rrf_rankings(
    *,
    documents: tuple[SearchDocumentInput, ...],
    bm25_scores: dict[str, float],
    vector_scores: dict[str, float],
    rrf_k: int,
    top_k: int,
    degraded_mode: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    """Fuse lexical and vector ranks using Reciprocal Rank Fusion (RRF)."""
    if not documents:
        return [], 0

    doc_map = {doc.doc_id: doc for doc in documents}

    bm25_ordered = sorted(
        documents,
        key=lambda d: (-bm25_scores.get(d.doc_id, 0.0), d.doc_id),
    )
    bm25_ranks = {
        doc.doc_id: rank for rank, doc in enumerate(bm25_ordered, start=1)
    }

    vector_ranks: dict[str, int] = {}
    if not degraded_mode and vector_scores:
        vec_ordered = sorted(
            vector_scores.keys(),
            key=lambda doc_id: (-vector_scores[doc_id], doc_id),
        )
        vector_ranks = {
            doc_id: rank for rank, doc_id in enumerate(vec_ordered, start=1)
        }

    candidates: list[dict[str, Any]] = []
    for doc_id, doc in doc_map.items():
        lex_score = bm25_scores.get(doc_id, 0.0)
        vec_score = None if degraded_mode else vector_scores.get(doc_id)
        matched_lex = lex_score > 0.0
        matched_vec = vec_score is not None and vec_score > 0.0
        if not matched_lex and not matched_vec:
            continue

        b_rank = bm25_ranks[doc_id]
        v_rank = vector_ranks.get(doc_id)
        rrf_score = 1.0 / (rrf_k + b_rank)
        if v_rank is not None:
            rrf_score += 1.0 / (rrf_k + v_rank)

        candidates.append(
            {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "bm25_score": round(lex_score, 6),
                "bm25_rank": b_rank,
                "vector_score": (
                    round(vec_score, 6) if vec_score is not None else None
                ),
                "vector_rank": v_rank,
                "rrf_score": round(rrf_score, 6),
            }
        )

    candidates.sort(
        key=lambda item: (
            -item["rrf_score"],
            -item["bm25_score"],
            item["doc_id"],
        )
    )
    total_matched = len(candidates)
    return candidates[:top_k], total_matched
