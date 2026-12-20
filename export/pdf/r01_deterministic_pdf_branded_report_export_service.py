"""Service entrypoint for R40-F24 deterministic PDF branded export."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from export.pdf.r01_deterministic_pdf_branded_report_export_adapter import (
    build_deterministic_html_and_ast,
    compute_artifact_sha256,
    compute_payload_hash,
)
from export.pdf.r01_deterministic_pdf_branded_report_export_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_identifier,
    validate_pdf_export_payload,
)


def execute_pdf_export(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F24 deterministic branded PDF/HTML report export."""
    tenant = validate_identifier(tenant_id, "tenant_id")
    idem_key = validate_identifier(idempotency_key, "idempotency_key")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("version must be a positive integer")

    req = validate_pdf_export_payload(payload)
    start = time.perf_counter()

    html_content, _ast, ast_node_count = build_deterministic_html_and_ast(req)
    html_bytes = len(html_content.encode("utf-8"))

    if degraded_mode:
        output_format = "html_fallback"
        degraded_fallback_used = True
        fallback_reason: str | None = "ses2_deterministic_html_export"
        cost_units = 1
    else:
        output_format = "pdfa"
        degraded_fallback_used = False
        fallback_reason = None
        cost_units = 3 + len(req.sections)

    artifact_sha256 = compute_artifact_sha256(
        html_content=html_content,
        pdfa_profile=req.pdfa_profile,
        output_format=output_format,
    )
    render_ms = round((time.perf_counter() - start) * 1000.0, 3)
    sla_under_900ms = render_ms < 900.0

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
        "report_title": req.report_title,
        "brand_name": req.brand_name,
        "pdfa_profile": req.pdfa_profile,
        "output_format": output_format,
        "section_count": len(req.sections),
        "html_bytes": html_bytes,
        "artifact_sha256": artifact_sha256,
        "ast_node_count": ast_node_count,
        "render_ms": render_ms,
        "sla_under_900ms": sla_under_900ms,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
