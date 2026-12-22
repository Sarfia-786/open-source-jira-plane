"""Service logic for R40-F30 Neural OCR & Attachment Ingestion."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_MS_PER_PAGE,
    validate_payload,
)


def select_ocr_engine(ocr_confidence: float) -> str:
    """Select OCR engine path from confidence score thresholds."""
    if ocr_confidence >= 0.92:
        return "tesseract_cpu_fast_path"
    if ocr_confidence >= 0.80:
        return "surya_layout"
    if ocr_confidence >= 0.65:
        return "paddle_ocr"
    return "minicpm_v_vision"


def normalize_boxes(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize word bounding boxes to rounded floats with dimensions."""
    normalized: list[dict[str, Any]] = []
    for entry in words:
        x0, y0, x1, y1 = entry["bbox"]
        box = [
            round(float(x0), 6),
            round(float(y0), 6),
            round(float(x1), 6),
            round(float(y1), 6),
        ]
        item: dict[str, Any] = {
            "text": entry["text"],
            "bbox": box,
            "width": round(box[2] - box[0], 6),
            "height": round(box[3] - box[1], 6),
        }
        if "confidence" in entry:
            item["confidence"] = round(float(entry["confidence"]), 6)
        normalized.append(item)
    return normalized


def _escape_md_cell(cell: str) -> str:
    """Escape pipe characters and normalize line breaks for Markdown."""
    cleaned = cell.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    return cleaned.replace("|", "\\|").strip()


def extract_markdown_table(table_rows: list[list[str]]) -> str:
    """Build a deterministic Markdown table string from rows."""
    if not table_rows:
        return ""
    col_count = max(len(row) for row in table_rows)
    if col_count == 0:
        return ""

    padded: list[list[str]] = []
    for row in table_rows:
        escaped = [_escape_md_cell(cell) for cell in row]
        while len(escaped) < col_count:
            escaped.append("")
        padded.append(escaped)

    header = "| " + " | ".join(padded[0]) + " |"
    separator = "| " + " | ".join(["---"] * col_count) + " |"
    lines = [header, separator]
    for row in padded[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _compute_extraction_sha256(digest_material: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical JSON extraction data."""
    encoded = json.dumps(
        digest_material,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    attachment_name: str,
    extraction_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Build a CloudEvents 1.0 envelope for the OCR extraction result."""
    event_time = datetime.now(timezone.utc).isoformat()
    return {
        "specversion": "1.0",
        "id": extraction_sha256[:32],
        "source": f"//kestrel/r40/{tenant_id}/ingest/ocr",
        "type": EVENT_TYPE,
        "datacontenttype": "application/json",
        "time": event_time,
        "subject": attachment_name,
        "tenantid": tenant_id,
        "actorid": actor_id,
        "data": data,
    }


def process_ocr_ingestion(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute deterministic R40-F30 OCR ingestion processing."""
    validated = validate_payload(payload)
    ocr_confidence = validated["ocr_confidence"]
    routed_engine = select_ocr_engine(ocr_confidence)
    normalized_boxes = normalize_boxes(validated["words"])
    markdown_table = extract_markdown_table(validated["table_rows"])
    measured_ms = validated["measured_ms_per_page"]
    sla_met = measured_ms < SLA_MS_PER_PAGE

    digest_material = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "attachment_name": validated["attachment_name"],
        "mime_type": validated["mime_type"],
        "page_count": validated["page_count"],
        "routed_engine": routed_engine,
        "ocr_confidence": ocr_confidence,
        "normalized_boxes": normalized_boxes,
        "markdown_table": markdown_table,
    }
    extraction_sha256 = _compute_extraction_sha256(digest_material)

    event_data = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "attachment_name": validated["attachment_name"],
        "mime_type": validated["mime_type"],
        "page_count": validated["page_count"],
        "routed_engine": routed_engine,
        "word_count": len(normalized_boxes),
        "extraction_sha256": extraction_sha256,
        "sla_met": sla_met,
        "measured_ms_per_page": measured_ms,
    }
    cloudevent = _build_cloudevent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        attachment_name=validated["attachment_name"],
        extraction_sha256=extraction_sha256,
        data=event_data,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "attachment_name": validated["attachment_name"],
        "mime_type": validated["mime_type"],
        "page_count": validated["page_count"],
        "routed_engine": routed_engine,
        "ocr_confidence": ocr_confidence,
        "normalized_boxes": normalized_boxes,
        "word_count": len(normalized_boxes),
        "markdown_table": markdown_table,
        "extraction_sha256": extraction_sha256,
        "sla_met": sla_met,
        "measured_ms_per_page": measured_ms,
        "cloudevent": cloudevent,
    }
