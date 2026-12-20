"""R&D Capitalization ASC 350-40 & SR&ED Ledger service for R40-F64."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Any

from .rd_capitalization_schema import (
    RdCapitalizationResult,
    validate_rd_capitalization_payload,
)

FEATURE_ID = "R40-F64"
CAPEX_PHASE = "application_development"
CSV_HEADER = [
    "epic_id",
    "phase",
    "classification",
    "hours",
    "hourly_rate_usd",
    "cost_usd",
    "sred_eligible",
]


def _require_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def _sha256_hex(payload: Any) -> str:
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def execute_r40_f64(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Classify R&D entries under ASC 350-40 and emit GAAP/IFRS CSV."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_rd_capitalization_payload(payload)

    capex_raw = 0.0
    opex_raw = 0.0
    sred_raw = 0.0

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)

    for entry in request.entries:
        cost_usd = entry.hours * entry.hourly_rate_usd
        if entry.phase == CAPEX_PHASE:
            classification = "CapEx"
            capex_raw += cost_usd
        else:
            classification = "OpEx"
            opex_raw += cost_usd

        if entry.sred_eligible:
            sred_raw += cost_usd

        writer.writerow(
            [
                entry.epic_id,
                entry.phase,
                classification,
                f"{entry.hours:.2f}",
                f"{entry.hourly_rate_usd:.2f}",
                f"{cost_usd:.2f}",
                str(entry.sred_eligible).lower(),
            ]
        )

    capex_total_usd = round(capex_raw, 2)
    opex_total_usd = round(opex_raw, 2)
    sred_eligible_usd = round(sred_raw, 2)
    total_usd = capex_total_usd + opex_total_usd
    capex_ratio_pct = (
        round(capex_total_usd / total_usd * 100.0, 2)
        if total_usd > 0.0
        else 0.0
    )
    signoff_locked = bool(request.cfo_signed and request.em_signed)
    audit_csv = buffer.getvalue()
    audit_csv_rows = len(request.entries)

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": request.schema_version,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_key,
        "fiscal_quarter": request.fiscal_quarter,
        "capex_total_usd": capex_total_usd,
        "opex_total_usd": opex_total_usd,
        "sred_eligible_usd": sred_eligible_usd,
        "capex_ratio_pct": capex_ratio_pct,
        "signoff_locked": signoff_locked,
        "audit_csv_rows": audit_csv_rows,
        "audit_csv": audit_csv,
    }
    digest_sha256 = _sha256_hex(digest_input)

    result = RdCapitalizationResult(
        feature_id=FEATURE_ID,
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        fiscal_quarter=request.fiscal_quarter,
        capex_total_usd=capex_total_usd,
        opex_total_usd=opex_total_usd,
        sred_eligible_usd=sred_eligible_usd,
        capex_ratio_pct=capex_ratio_pct,
        signoff_locked=signoff_locked,
        audit_csv_rows=audit_csv_rows,
        audit_csv=audit_csv,
        digest_sha256=digest_sha256,
    )
    return result.to_dict()
