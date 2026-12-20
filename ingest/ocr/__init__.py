"""Neural OCR and attachment ingestion package (R40-F30)."""

from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_adapter import (
    R34NeuralOcrIngestionAdapter,
    execute_r40_f30,
)
from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_schema import (
    ALLOWED_MIME_TYPES,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_MS_PER_PAGE,
    validate_payload,
)
from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_service import (
    extract_markdown_table,
    normalize_boxes,
    process_ocr_ingestion,
    select_ocr_engine,
)

__all__ = [
    "ALLOWED_MIME_TYPES",
    "EVENT_TYPE",
    "FEATURE_ID",
    "R34NeuralOcrIngestionAdapter",
    "SCHEMA_VERSION",
    "SLA_MS_PER_PAGE",
    "execute_r40_f30",
    "extract_markdown_table",
    "normalize_boxes",
    "process_ocr_ingestion",
    "select_ocr_engine",
    "validate_payload",
]
