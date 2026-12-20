"""Service entrypoint for R40-F14 hybrid lexical-vector search adapter."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

from search.meili.r24_hybrid_lexical_vector_search_adapter_adapter import (
    fuse_rrf_rankings,
    prefilter_authorized_documents,
    score_bm25,
    score_quantized_ann,
)
from search.meili.r24_hybrid_lexical_vector_search_adapter_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_hybrid_search_payload,
)

SLA_SEARCH_MS = 45.0
DEGRADED_FALLBACK_REASON = "ses2_vector_index_degraded_lexical_only"
GENESIS_CHECKSUM = "0" * 64


def _compute_audit_checksum(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload_hash: str,
    version: int,
    degraded_mode: bool = False,
) -> str:
    """Compute chained SHA-256 audit checksum via plane.r40_batch1.engine."""
    return str(
        compute_chained_checksum(
            prev_checksum=GENESIS_CHECKSUM,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
            payload_hash=payload_hash,
            step_index=version,
        )
    )


def execute_hybrid_search(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F14 hybrid lexical-vector search with R22 ACL pre-filter."""
    started_at = time.perf_counter()

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("idempotency_key must be a non-empty string")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be an integer >= 1")

    clean_tenant = tenant_id.strip()
    clean_key = idempotency_key.strip()
    validated = validate_hybrid_search_payload(payload)

    prefiltered = prefilter_authorized_documents(
        tenant_id=clean_tenant,
        required_permission_mask=validated.required_permission_mask,
        documents=validated.documents,
    )

    bm25_scores = score_bm25(
        validated.query,
        prefiltered.authorized_docs,
    )

    if degraded_mode:
        vector_scores: dict[str, float] = {}
        fallback_reason: str | None = DEGRADED_FALLBACK_REASON
    else:
        vector_scores = score_quantized_ann(
            validated.query_vector,
            prefiltered.authorized_docs,
        )
        fallback_reason = None

    results, total_matched = fuse_rrf_rankings(
        documents=prefiltered.authorized_docs,
        bm25_scores=bm25_scores,
        vector_scores=vector_scores,
        rrf_k=validated.rrf_k,
        top_k=validated.top_k,
        degraded_mode=degraded_mode,
    )

    next_checkpoint_seq = validated.checkpoint_seq + len(validated.documents)
    payload_hash = compute_payload_hash(payload)
    audit_checksum = _compute_audit_checksum(
        tenant_id=clean_tenant,
        idempotency_key=clean_key,
        payload_hash=payload_hash,
        version=version,
        degraded_mode=degraded_mode,
    )

    search_latency_ms = round((time.perf_counter() - started_at) * 1000.0, 4)
    sla_under_45ms = search_latency_ms < SLA_SEARCH_MS

    response: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "query": validated.query,
        "results": results,
        "total_matched": total_matched,
        "filtered_out_count": prefiltered.filtered_out_count,
        "bitmap_excluded_count": prefiltered.bitmap_excluded_count,
        "next_checkpoint_seq": next_checkpoint_seq,
        "search_latency_ms": search_latency_ms,
        "sla_under_45ms": sla_under_45ms,
        "degraded_fallback_used": bool(degraded_mode),
        "fallback_reason": fallback_reason,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
    return response
