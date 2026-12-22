"""Deterministic PDF branded report export package (R40-F24)."""

from export.pdf.r01_deterministic_pdf_branded_report_export_adapter import (
    build_deterministic_html_and_ast,
    compute_artifact_sha256,
    compute_payload_hash,
)
from export.pdf.r01_deterministic_pdf_branded_report_export_schema import (
    ALLOWED_PDFA_PROFILES,
    DEFAULT_BRAND_NAME,
    DEFAULT_PDFA_PROFILE,
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    PdfExportRequest,
    ReportSection,
    validate_identifier,
    validate_pdf_export_payload,
)
from export.pdf.r01_deterministic_pdf_branded_report_export_service import (
    execute_pdf_export,
)

__all__ = [
    "ALLOWED_PDFA_PROFILES",
    "DEFAULT_BRAND_NAME",
    "DEFAULT_PDFA_PROFILE",
    "ENTITY_TABLE",
    "EVENT_TYPE",
    "FEATURE_ID",
    "PdfExportRequest",
    "ReportSection",
    "SCHEMA_VERSION",
    "build_deterministic_html_and_ast",
    "compute_artifact_sha256",
    "compute_payload_hash",
    "execute_pdf_export",
    "validate_identifier",
    "validate_pdf_export_payload",
]
