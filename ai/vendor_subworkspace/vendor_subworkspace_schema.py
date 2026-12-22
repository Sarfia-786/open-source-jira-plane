"""Schema validation for vendor scoped sub-workspace (R40-F63)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
DEFAULT_INCLUDED_GUEST_SEATS = 3


@dataclass(frozen=True)
class VendorRecord:
    """Validated record evaluated for vendor sub-workspace exposure."""

    record_id: str
    project_id: str
    visibility: str
    comment_text: str


@dataclass(frozen=True)
class VendorSubworkspaceInput:
    """Validated input request for the R40-F63 sub-workspace service."""

    schema_version: str
    vendor_org: str
    subworkspace_slug: str
    allowed_project_ids: tuple[str, ...]
    records: tuple[VendorRecord, ...]
    active_contributors: int
    included_guest_seats: int = DEFAULT_INCLUDED_GUEST_SEATS


@dataclass(frozen=True)
class VendorSubworkspaceResult:
    """Structured result returned by the R40-F63 sub-workspace service."""

    feature_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    vendor_org: str
    subworkspace_slug: str
    exposed_records: list[dict[str, str]]
    redacted_count: int
    blocked_cross_project_count: int
    billable_contributor_overage: int
    zero_leak_verified: bool
    digest_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the result into a plain dictionary."""
        return {
            "feature_id": self.feature_id,
            "tenant_id": self.tenant_id,
            "actor_id": self.actor_id,
            "idempotency_key": self.idempotency_key,
            "vendor_org": self.vendor_org,
            "subworkspace_slug": self.subworkspace_slug,
            "exposed_records": self.exposed_records,
            "redacted_count": self.redacted_count,
            "blocked_cross_project_count": self.blocked_cross_project_count,
            "billable_contributor_overage": self.billable_contributor_overage,
            "zero_leak_verified": self.zero_leak_verified,
            "digest_sha256": self.digest_sha256,
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def _require_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"{field_name} must be an integer."
        raise ValueError(msg)
    if value < 0:
        msg = f"{field_name} must be >= 0."
        raise ValueError(msg)
    return value


def validate_vendor_subworkspace_payload(
    payload: Mapping[str, Any],
) -> VendorSubworkspaceInput:
    """Validate and normalize an R40-F63 request payload."""
    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    vendor_org = _require_non_empty_str(
        payload.get("vendor_org"),
        "vendor_org",
    )
    subworkspace_slug = _require_non_empty_str(
        payload.get("subworkspace_slug"),
        "subworkspace_slug",
    )

    raw_allowed = payload.get("allowed_project_ids")
    if not isinstance(raw_allowed, list) or not raw_allowed:
        msg = "allowed_project_ids must be a non-empty list."
        raise ValueError(msg)

    allowed_project_ids = tuple(
        _require_non_empty_str(item, f"allowed_project_ids[{index}]")
        for index, item in enumerate(raw_allowed)
    )

    raw_records = payload.get("records")
    if not isinstance(raw_records, list):
        msg = "records must be a list."
        raise ValueError(msg)

    records: list[VendorRecord] = []
    for index, raw_record in enumerate(raw_records):
        if not isinstance(raw_record, Mapping):
            msg = f"records[{index}] must be a mapping."
            raise ValueError(msg)
        record_id = _require_non_empty_str(
            raw_record.get("record_id"),
            f"records[{index}].record_id",
        )
        project_id = _require_non_empty_str(
            raw_record.get("project_id"),
            f"records[{index}].project_id",
        )
        visibility = _require_non_empty_str(
            raw_record.get("visibility"),
            f"records[{index}].visibility",
        )
        comment_text = raw_record.get("comment_text")
        if not isinstance(comment_text, str):
            msg = f"records[{index}].comment_text must be a string."
            raise ValueError(msg)
        records.append(
            VendorRecord(
                record_id=record_id,
                project_id=project_id,
                visibility=visibility,
                comment_text=comment_text,
            )
        )

    active_contributors = _require_non_negative_int(
        payload.get("active_contributors"),
        "active_contributors",
    )
    included_guest_seats = _require_non_negative_int(
        payload.get("included_guest_seats", DEFAULT_INCLUDED_GUEST_SEATS),
        "included_guest_seats",
    )

    return VendorSubworkspaceInput(
        schema_version=schema_version,
        vendor_org=vendor_org,
        subworkspace_slug=subworkspace_slug,
        allowed_project_ids=allowed_project_ids,
        records=tuple(records),
        active_contributors=active_contributors,
        included_guest_seats=included_guest_seats,
    )
