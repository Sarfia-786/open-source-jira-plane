"""External agency / vendor scoped sub-workspace service for R40-F63."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .vendor_subworkspace_schema import (
    VendorSubworkspaceResult,
    validate_vendor_subworkspace_payload,
)

FEATURE_ID = "R40-F63"
REDACTED_TEXT = "[REDACTED_INTERNAL]"
EXTERNAL_VISIBILITY = "external"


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


def execute_r40_f63(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Enforce row-level isolation and redaction for vendor sub-workspaces."""
    clean_tenant = _require_identifier(tenant_id, "tenant_id")
    clean_actor = _require_identifier(actor_id, "actor_id")
    clean_key = _require_identifier(idempotency_key, "idempotency_key")
    request = validate_vendor_subworkspace_payload(payload)

    allowed_set = set(request.allowed_project_ids)
    exposed_records: list[dict[str, str]] = []
    redacted_count = 0
    blocked_cross_project_count = 0

    for record in request.records:
        if record.project_id not in allowed_set:
            blocked_cross_project_count += 1
            continue

        if record.visibility != EXTERNAL_VISIBILITY:
            comment_text = REDACTED_TEXT
            redacted_count += 1
        else:
            comment_text = record.comment_text

        exposed_records.append(
            {
                "record_id": record.record_id,
                "project_id": record.project_id,
                "visibility": record.visibility,
                "comment_text": comment_text,
            }
        )

    billable_contributor_overage = max(
        0,
        request.active_contributors - request.included_guest_seats,
    )
    zero_leak_verified = all(
        r["project_id"] in allowed_set
        and (
            r["visibility"] == EXTERNAL_VISIBILITY
            or r["comment_text"] == REDACTED_TEXT
        )
        for r in exposed_records
    )

    digest_input = {
        "feature_id": FEATURE_ID,
        "schema_version": request.schema_version,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_key,
        "vendor_org": request.vendor_org,
        "subworkspace_slug": request.subworkspace_slug,
        "exposed_records": exposed_records,
        "redacted_count": redacted_count,
        "blocked_cross_project_count": blocked_cross_project_count,
        "billable_contributor_overage": billable_contributor_overage,
        "zero_leak_verified": zero_leak_verified,
    }
    digest_sha256 = _sha256_hex(digest_input)

    result = VendorSubworkspaceResult(
        feature_id=FEATURE_ID,
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_key,
        vendor_org=request.vendor_org,
        subworkspace_slug=request.subworkspace_slug,
        exposed_records=exposed_records,
        redacted_count=redacted_count,
        blocked_cross_project_count=blocked_cross_project_count,
        billable_contributor_overage=billable_contributor_overage,
        zero_leak_verified=zero_leak_verified,
        digest_sha256=digest_sha256,
    )
    return result.to_dict()
