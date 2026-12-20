"""Service entrypoint for R40-F23 embedded analytics dashboards."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from analytics.bi.r37_embedded_analytics_executive_dashboards_adapter import (
    compute_kpi_rollup,
    compute_payload_hash,
    mint_and_verify_embed_jwt,
)
from analytics.bi.r37_embedded_analytics_executive_dashboards_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_bi_embed_payload,
    validate_identifier,
)


def execute_bi_embed(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F23 BI embed minting and executive KPI rollup."""
    tenant = validate_identifier(tenant_id, "tenant_id")
    idem_key = validate_identifier(idempotency_key, "idempotency_key")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be a positive integer")

    req = validate_bi_embed_payload(payload)
    start = time.perf_counter()

    kpi_rollup = compute_kpi_rollup(req.widgets)
    if degraded_mode:
        embed_token: str | None = None
        jwt_alg: str | None = None
        jwt_verified = False
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_cached_bi_snapshot"
        cost_units = 1
    else:
        embed_token, jwt_alg, jwt_verified = mint_and_verify_embed_jwt(
            tenant_id=tenant,
            viewer_id=req.viewer_id,
            dashboard_id=req.dashboard_id,
            ttl_seconds=req.ttl_seconds,
        )
        degraded_fallback_used = False
        fallback_reason = None
        cost_units = 2 + len(req.widgets)

    render_ms = round((time.perf_counter() - start) * 1000.0, 3)
    sla_under_250ms = render_ms < 250.0
    payload_hash = compute_payload_hash(payload)
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant,
        idempotency_key=idem_key,
        status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
        payload_hash=payload_hash,
        step_index=version,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant,
        "dashboard_id": req.dashboard_id,
        "viewer_id": req.viewer_id,
        "ttl_seconds": req.ttl_seconds,
        "schedule_cron": req.schedule_cron,
        "embed_token": embed_token,
        "jwt_alg": jwt_alg,
        "jwt_verified": jwt_verified,
        "kpi_rollup": kpi_rollup,
        "render_ms": render_ms,
        "sla_under_250ms": sla_under_250ms,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
