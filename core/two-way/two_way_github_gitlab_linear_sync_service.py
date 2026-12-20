"""R40-F06 service: Two-Way GitHub/GitLab/Linear Sync."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

_DIR = Path(__file__).resolve().parent


def _load_sibling(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, _DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_schema = _load_sibling(
    "two_way_github_gitlab_linear_sync_schema.py",
    "core_twoway_schema",
)
_adapter = _load_sibling(
    "two_way_github_gitlab_linear_sync_adapter.py",
    "core_twoway_adapter",
)

FEATURE_ID = _schema.FEATURE_ID
SCHEMA_VERSION = _schema.SCHEMA_VERSION
EVENT_TYPE = _schema.EVENT_TYPE


def execute_two_way_sync(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    req = _schema.validate_two_way_sync_payload(payload)
    payload_hash = compute_payload_hash(payload)

    webhook_verified = None
    if req.webhook_provider and req.webhook_signature:
        env_var = f"PLANE_WEBHOOK_SECRET_{req.webhook_provider.upper()}"
        secret = os.environ.get(env_var, "")
        webhook_verified = _adapter.verify_webhook_signature(
            provider=req.webhook_provider,
            raw_body=req.webhook_payload_raw,
            signature=req.webhook_signature,
            secret=secret,
        )
        if not webhook_verified:
            raise ValueError(
                "Webhook HMAC-SHA256 signature verification failed."
            )

    query_plan = _adapter.build_cost_based_query_plan(
        providers=req.providers,
        total_records=len(req.records),
        required_permission_mask=req.required_permission_mask,
        memory_ceiling_mb=req.memory_ceiling_mb,
    )

    if degraded_mode:
        # [SES-2] Deterministic Plane-local fallback (<50ms) when external pools degrade
        audit_checksum = compute_chained_checksum(
            prev_checksum="0" * 64,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            status="DEGRADED_FALLBACK",
            payload_hash=payload_hash,
            step_index=version,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "query": req.query,
            "sync_direction": req.sync_direction,
            "conflict_policy": req.conflict_policy,
            "query_plan": query_plan,
            "pushdown_providers": sorted(req.providers),
            "ranked_results": [],
            "total_matched": 0,
            "filtered_out_count": len(req.records),
            "bitmap_excluded_count": 0,
            "conflicts_resolved": [],
            "estimated_memory_bytes": 0,
            "spilled_to_disk": False,
            "next_cursor": "",
            "webhook_verified": webhook_verified,
            "degraded_fallback_used": True,
            "fallback_reason": "ses2_circuit_open_or_pool_degraded",
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
        }

    fused = _adapter.reciprocal_rank_fusion_sync(
        tenant_id=tenant_id,
        providers=req.providers,
        records=req.records,
        max_results=req.max_results,
        required_permission_mask=req.required_permission_mask,
        conflict_policy=req.conflict_policy,
        sync_direction=req.sync_direction,
        memory_ceiling_bytes=query_plan["memory_ceiling_bytes"],
        cursor=req.cursor,
    )
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status="COMPLETED",
        payload_hash=payload_hash,
        step_index=version,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "query": req.query,
        "sync_direction": req.sync_direction,
        "conflict_policy": req.conflict_policy,
        "query_plan": query_plan,
        "pushdown_providers": fused["pushdown_providers"],
        "ranked_results": fused["ranked_results"],
        "total_matched": fused["total_matched"],
        "filtered_out_count": fused["filtered_out_count"],
        "bitmap_excluded_count": fused["bitmap_excluded_count"],
        "conflicts_resolved": fused["conflicts_resolved"],
        "estimated_memory_bytes": fused["estimated_memory_bytes"],
        "spilled_to_disk": fused["spilled_to_disk"],
        "next_cursor": fused["next_cursor"],
        "webhook_verified": webhook_verified,
        "degraded_fallback_used": False,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
