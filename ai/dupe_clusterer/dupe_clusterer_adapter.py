"""Public adapter entrypoint for R40-F42 Duplicate Issue Clusterer."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ai.dupe_clusterer.dupe_clusterer_schema import validate_request
from ai.dupe_clusterer.dupe_clusterer_service import cluster_duplicates


def _require_identifier(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def execute_r40_f42(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Execute R40-F42 duplicate and near-collision clustering."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_request(payload)
    return cluster_duplicates(clean_tenant, clean_actor, clean_key, request)
