"""Domain service for R40-F19 zero-friction importer and templates."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from plane.r40_batch1.engine import compute_chained_checksum

from .zero_friction_importer_interactive_templates_adapter import (
    build_state_machine,
    hydrate_template,
    normalize_items,
)
from .zero_friction_importer_interactive_templates_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_importer_payload,
)


def execute_importer_templates(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute onboarding importer normalization and template hydration."""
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

    start = time.perf_counter()
    validated = validate_importer_payload(payload)
    state_machine = build_state_machine(validated.current_step)
    mapped_items, conflicts = normalize_items(
        tenant_id=tenant_id,
        source_platform=validated.source_platform,
        items=validated.items,
    )
    template_bundle = hydrate_template(
        validated.template_id, static_only=degraded_mode
    )

    degraded_fallback_used = False
    fallback_reason: str | None = None
    if degraded_mode:
        degraded_fallback_used = True
        fallback_reason = "ses2_static_template_hydration"

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 4)

    audit_material = {
        "feature_id": FEATURE_ID,
        "tenant_id": tenant_id,
        "source_platform": validated.source_platform,
        "template_id": validated.template_id,
        "current_step": validated.current_step,
        "imported_count": len(mapped_items),
        "duplicate_conflict_count": len(conflicts),
        "dry_run": validated.dry_run,
    }
    payload_hash = hashlib.sha256(
        json.dumps(audit_material, sort_keys=True).encode("utf-8")
    ).hexdigest()

    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status="DEGRADED_FALLBACK" if degraded_mode else "COMPLETED",
        payload_hash=payload_hash,
        step_index=version,
    )

    cost_units = 1 if degraded_mode else 2 + len(mapped_items)

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "entity_table": ENTITY_TABLE,
        "tenant_id": tenant_id,
        "source_platform": validated.source_platform,
        "template_id": validated.template_id,
        "state_machine": state_machine,
        "imported_count": len(mapped_items),
        "duplicate_conflicts": conflicts,
        "mapped_items": mapped_items,
        "template_bundle": template_bundle,
        "dry_run": validated.dry_run,
        "lcp_budget_ms": elapsed_ms,
        "sla_under_1200ms": elapsed_ms < 1200.0,
        "degraded_fallback_used": degraded_fallback_used,
        "fallback_reason": fallback_reason,
        "audit_checksum": audit_checksum,
        "cost_units": cost_units,
    }
