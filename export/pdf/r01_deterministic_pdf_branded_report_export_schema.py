"""Schema and strict validation for R40-F24 deterministic PDF export."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F24"
SCHEMA_VERSION = "contracts.pdf.render.http.v1"
EVENT_TYPE = "com.kestrel.r40.r01_deterministic_pdf_branded_report_export.v1"
ENTITY_TABLE = "open_source_jira_plane_document_export_jobs_f24"

DEFAULT_BRAND_NAME = "Plane Enterprise"
DEFAULT_PDFA_PROFILE = "PDF/A-2b"
ALLOWED_PDFA_PROFILES = frozenset({"PDF/A-1b", "PDF/A-2b", "PDF/A-3b"})


@dataclass(frozen=True)
class ReportSection:
    """Validated report section containing heading and body text."""

    heading: str
    body: str


@dataclass(frozen=True)
class PdfExportRequest:
    """Validated request payload for R40-F24 deterministic PDF export."""

    report_title: str
    brand_name: str
    pdfa_profile: str
    sections: tuple[ReportSection, ...]
    watermark: str


def validate_identifier(value: Any, field_name: str) -> str:
    """Validate that a required string field is non-empty after stripping."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must be a non-empty string")
    return cleaned


def _validate_section(item: Any, index: int) -> ReportSection:
    """Validate a single section dictionary with heading and body."""
    if not isinstance(item, dict):
        raise ValueError(f"sections[{index}] must be a dict")
    heading = validate_identifier(
        item.get("heading"),
        f"sections[{index}].heading",
    )
    body = validate_identifier(
        item.get("body"),
        f"sections[{index}].body",
    )
    return ReportSection(heading=heading, body=body)


def validate_pdf_export_payload(payload: dict[str, Any]) -> PdfExportRequest:
    """Validate and normalize the R40-F24 input payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    report_title = validate_identifier(
        payload.get("report_title"),
        "report_title",
    )

    raw_brand = payload.get("brand_name", DEFAULT_BRAND_NAME)
    if raw_brand is None:
        brand_name = DEFAULT_BRAND_NAME
    else:
        brand_name = validate_identifier(raw_brand, "brand_name")

    raw_profile = payload.get("pdfa_profile", DEFAULT_PDFA_PROFILE)
    if raw_profile is None:
        pdfa_profile = DEFAULT_PDFA_PROFILE
    elif not isinstance(raw_profile, str):
        raise ValueError("pdfa_profile must be a valid PDF/A profile string")
    else:
        pdfa_profile = raw_profile.strip()
    if pdfa_profile not in ALLOWED_PDFA_PROFILES:
        allowed = ", ".join(sorted(ALLOWED_PDFA_PROFILES))
        raise ValueError(f"pdfa_profile must be one of: {allowed}")

    raw_sections = payload.get("sections")
    if not isinstance(raw_sections, list) or not raw_sections:
        raise ValueError("sections must be a non-empty list")
    sections = tuple(
        _validate_section(item, idx) for idx, item in enumerate(raw_sections)
    )

    raw_watermark = payload.get("watermark", "")
    if raw_watermark is None:
        watermark = ""
    elif not isinstance(raw_watermark, str):
        raise ValueError("watermark must be a string")
    else:
        watermark = raw_watermark.strip()

    return PdfExportRequest(
        report_title=report_title,
        brand_name=brand_name,
        pdfa_profile=pdfa_profile,
        sections=sections,
        watermark=watermark,
    )
