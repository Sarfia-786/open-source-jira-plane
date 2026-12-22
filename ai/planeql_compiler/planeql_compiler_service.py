"""Deterministic NL-to-PlaneQL compiler service for R40-F48."""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from ai.planeql_compiler.planeql_compiler_schema import (
    ALLOWLISTED_FIELDS,
    SCHEMA_VERSION,
    PlaneQLCompileRequest,
)

FEATURE_ID = "R40-F48"
EVENT_TYPE = "com.kestrel.r40.natural_language_planeql_compiler_saved_views.v1"
COMPILE_SLA_MS = 150
EVENT_SOURCE = "urn:kestrel:ai:planeql_compiler"

_KV_PATTERN = re.compile(
    r"\b(priority|status|assignee|label|cycle)\s*(?::|=|\bis\b)\s*"
    r"\"?([a-zA-Z0-9_.\-]+)\"?",
    re.IGNORECASE,
)
_PRIORITY_WORDS = ("urgent", "critical", "high", "medium", "low")
_STATUS_WORDS = (
    "in_progress",
    "backlog",
    "blocked",
    "todo",
    "open",
    "done",
    "closed",
)


def _extract_ast_nodes(nl_query: str) -> list[dict[str, str]]:
    """Parse allowlisted PlaneQL AST nodes deterministically from NL query."""
    found: set[tuple[str, str]] = set()
    for match in _KV_PATTERN.finditer(nl_query):
        field = match.group(1).lower()
        value = match.group(2).lower()
        if field in ALLOWLISTED_FIELDS:
            found.add((field, value))

    lower_query = nl_query.lower().replace("in progress", "in_progress")
    if not any(field == "priority" for field, _ in found):
        for word in _PRIORITY_WORDS:
            if re.search(rf"\b{word}\b", lower_query):
                found.add(("priority", word))
                break

    if not any(field == "status" for field, _ in found):
        for word in _STATUS_WORDS:
            if re.search(rf"\b{word}\b", lower_query):
                found.add(("status", word))
                break

    return [
        {"field": field, "op": "eq", "value": value}
        for field, value in sorted(found)
    ]


def _build_elastic_dsl(
    tenant_id: str,
    rbac_scopes: tuple[str, ...],
    ast_nodes: list[dict[str, str]],
) -> dict[str, Any]:
    """Build R24 Elastic DSL bool filter scoped to tenant and RBAC."""
    filters = [{"term": {node["field"]: node["value"]}} for node in ast_nodes]
    return {
        "bool": {
            "must": [
                {"term": {"tenant_id": tenant_id}},
                {"terms": {"rbac_scope": sorted(set(rbac_scopes))}},
            ],
            "filter": filters,
        }
    }


def _sha256_json(data: Any) -> str:
    """Compute canonical SHA-256 hex digest of JSON-serializable data."""
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compile_planeql(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: PlaneQLCompileRequest,
) -> dict[str, Any]:
    """Compile a validated NL query into PlaneQL AST and Elastic DSL."""
    start = time.perf_counter()
    ast_nodes = _extract_ast_nodes(request.nl_query)
    elastic_dsl = _build_elastic_dsl(
        tenant_id=tenant_id,
        rbac_scopes=request.rbac_scopes,
        ast_nodes=ast_nodes,
    )
    digest_sha256 = _sha256_json(
        {
            "tenant_id": tenant_id,
            "view_name": request.view_name,
            "rbac_scopes": sorted(set(request.rbac_scopes)),
            "ast_nodes": ast_nodes,
        }
    )
    event_id = _sha256_json(
        {
            "event_type": EVENT_TYPE,
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
            "digest_sha256": digest_sha256,
        }
    )[:32]
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 4)

    cloudevent = {
        "specversion": "1.0",
        "id": event_id,
        "source": EVENT_SOURCE,
        "type": EVENT_TYPE,
        "subject": request.view_name or "saved_view",
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "data": {
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            "view_name": request.view_name,
            "ast_nodes": ast_nodes,
            "elastic_dsl": elastic_dsl,
            "digest_sha256": digest_sha256,
            "compile_sla_ms": COMPILE_SLA_MS,
        },
    }

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": elapsed_ms <= COMPILE_SLA_MS,
        "measured_latency_ms": elapsed_ms,
        "compile_sla_ms": COMPILE_SLA_MS,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "view_name": request.view_name,
        "ast_nodes": ast_nodes,
        "elastic_dsl": elastic_dsl,
    }
