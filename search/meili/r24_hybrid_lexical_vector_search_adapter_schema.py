"""Schema and validation for R40-F14 hybrid lexical-vector search adapter."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F14"
SCHEMA_VERSION = "contracts.search.hybrid.http.v1"
EVENT_TYPE = "com.kestrel.r40.r24_hybrid_lexical_vector_search_adapter.v1"

MAX_QUERY_LEN = 512
MIN_RRF_K = 1
MAX_RRF_K = 200
DEFAULT_RRF_K = 60
MIN_TOP_K = 1
MAX_TOP_K = 100
DEFAULT_TOP_K = 10
DEFAULT_REQUIRED_PERMISSION_MASK = 1
DEFAULT_CHECKPOINT_SEQ = 0
DEFAULT_PERMISSION_BITMASK = 0xFFFFFFFF


@dataclass(frozen=True)
class SearchDocumentInput:
    """Validated searchable document with tenant and permission metadata."""

    doc_id: str
    title: str
    body: str
    allowed_tenants: frozenset[str]
    permission_bitmask: int = DEFAULT_PERMISSION_BITMASK
    embedding: tuple[float, ...] | None = None


@dataclass(frozen=True)
class HybridSearchPayload:
    """Validated payload for R40-F14 hybrid search execution."""

    schema_version: str
    query: str
    query_vector: tuple[float, ...] | None
    rrf_k: int
    top_k: int
    required_permission_mask: int
    checkpoint_seq: int
    documents: tuple[SearchDocumentInput, ...]


def _require_non_empty_str(
    value: Any,
    field_name: str,
    max_len: int | None = None,
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    cleaned = value.strip()
    if max_len is not None and len(cleaned) > max_len:
        raise ValueError(
            f"{field_name} exceeds maximum length of {max_len} characters"
        )
    return cleaned


def _require_int(
    value: Any,
    field_name: str,
    low: int | None = None,
    high: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if low is not None and value < low:
        raise ValueError(f"{field_name} must be >= {low}")
    if high is not None and value > high:
        raise ValueError(f"{field_name} must be <= {high}")
    return value


def _validate_float_vector(
    value: Any,
    field_name: str,
) -> tuple[float, ...] | None:
    if value is None:
        return None
    if not isinstance(value, list) or len(value) == 0:
        raise ValueError(f"{field_name} must be a non-empty list of floats")
    result: list[float] = []
    for idx, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError(f"{field_name}[{idx}] must be a finite number")
        num = float(item)
        if not math.isfinite(num):
            raise ValueError(f"{field_name}[{idx}] must be a finite number")
        result.append(num)
    return tuple(result)


def _validate_document(raw: Any, index: int) -> SearchDocumentInput:
    if not isinstance(raw, dict):
        raise ValueError(f"documents[{index}] must be a dict")
    doc_id = _require_non_empty_str(
        raw.get("doc_id"),
        f"documents[{index}].doc_id",
    )
    title = raw.get("title")
    if not isinstance(title, str):
        raise ValueError(f"documents[{index}].title must be a string")
    body = raw.get("body")
    if not isinstance(body, str):
        raise ValueError(f"documents[{index}].body must be a string")

    raw_tenants = raw.get("allowed_tenants")
    if not isinstance(raw_tenants, list):
        raise ValueError(
            f"documents[{index}].allowed_tenants must be a list of strings"
        )
    tenants: list[str] = []
    for t_idx, tenant in enumerate(raw_tenants):
        tenants.append(
            _require_non_empty_str(
                tenant,
                f"documents[{index}].allowed_tenants[{t_idx}]",
            )
        )

    permission_bitmask = _require_int(
        raw.get("permission_bitmask", DEFAULT_PERMISSION_BITMASK),
        f"documents[{index}].permission_bitmask",
        low=0,
    )
    embedding = _validate_float_vector(
        raw.get("embedding"),
        f"documents[{index}].embedding",
    )
    return SearchDocumentInput(
        doc_id=doc_id,
        title=title,
        body=body,
        allowed_tenants=frozenset(tenants),
        permission_bitmask=permission_bitmask,
        embedding=embedding,
    )


def validate_hybrid_search_payload(
    payload: dict[str, Any],
) -> HybridSearchPayload:
    """Validate and normalize an R40-F14 hybrid search payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be '{SCHEMA_VERSION}', "
            f"got {schema_version!r}"
        )

    query = _require_non_empty_str(
        payload.get("query"),
        "query",
        max_len=MAX_QUERY_LEN,
    )
    query_vector = _validate_float_vector(
        payload.get("query_vector"),
        "query_vector",
    )
    rrf_k = _require_int(
        payload.get("rrf_k", DEFAULT_RRF_K),
        "rrf_k",
        low=MIN_RRF_K,
        high=MAX_RRF_K,
    )
    top_k = _require_int(
        payload.get("top_k", DEFAULT_TOP_K),
        "top_k",
        low=MIN_TOP_K,
        high=MAX_TOP_K,
    )
    required_permission_mask = _require_int(
        payload.get(
            "required_permission_mask",
            DEFAULT_REQUIRED_PERMISSION_MASK,
        ),
        "required_permission_mask",
        low=0,
    )
    checkpoint_seq = _require_int(
        payload.get("checkpoint_seq", DEFAULT_CHECKPOINT_SEQ),
        "checkpoint_seq",
        low=0,
    )

    raw_docs = payload.get("documents")
    if not isinstance(raw_docs, list) or len(raw_docs) == 0:
        raise ValueError("documents must be a non-empty list")
    documents = tuple(
        _validate_document(raw, idx) for idx, raw in enumerate(raw_docs)
    )

    return HybridSearchPayload(
        schema_version=schema_version,
        query=query,
        query_vector=query_vector,
        rrf_k=rrf_k,
        top_k=top_k,
        required_permission_mask=required_permission_mask,
        checkpoint_seq=checkpoint_seq,
        documents=documents,
    )
