"""Schema validation for R40-F30 Neural OCR & Attachment Ingestion."""

from typing import Any

FEATURE_ID = "R40-F30"
SCHEMA_VERSION = "contracts.pdf.ops.http.v1"
EVENT_TYPE = "com.kestrel.r40.r34_neural_ocr_r43_attachment_ingestion.v1"
SLA_MS_PER_PAGE = 180.0

ALLOWED_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/tiff",
    }
)


def _is_real_number(value: Any) -> bool:
    """Return True if value is int or float and not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_unit_float(value: Any, field_name: str) -> float:
    """Validate a numeric value lies within [0.0, 1.0]."""
    if not _is_real_number(value):
        raise ValueError(f"{field_name} must be a number in [0.0, 1.0]")
    num = float(value)
    if num < 0.0 or num > 1.0:
        raise ValueError(f"{field_name} must be between 0.0 and 1.0")
    return num


def _validate_words(raw_words: Any) -> list[dict[str, Any]]:
    """Validate OCR word tokens and normalized bounding boxes."""
    if not isinstance(raw_words, list):
        raise ValueError("words must be a list of dicts")
    validated: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_words):
        if not isinstance(entry, dict):
            raise ValueError(f"words[{idx}] must be a dict")
        text = entry.get("text")
        if not isinstance(text, str):
            raise ValueError(f"words[{idx}].text must be a string")
        bbox = entry.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            raise ValueError(
                f"words[{idx}].bbox must be a list of 4 coordinates"
            )
        x0 = _validate_unit_float(bbox[0], f"words[{idx}].bbox[0]")
        y0 = _validate_unit_float(bbox[1], f"words[{idx}].bbox[1]")
        x1 = _validate_unit_float(bbox[2], f"words[{idx}].bbox[2]")
        y1 = _validate_unit_float(bbox[3], f"words[{idx}].bbox[3]")
        if x0 > x1 or y0 > y1:
            raise ValueError(
                f"words[{idx}].bbox requires x0 <= x1 and y0 <= y1"
            )
        item: dict[str, Any] = {
            "text": text,
            "bbox": [x0, y0, x1, y1],
        }
        if "confidence" in entry and entry["confidence"] is not None:
            item["confidence"] = _validate_unit_float(
                entry["confidence"],
                f"words[{idx}].confidence",
            )
        validated.append(item)
    return validated


def _validate_table_rows(raw_rows: Any) -> list[list[str]]:
    """Validate optional table rows as a list of string lists."""
    if raw_rows is None:
        return []
    if not isinstance(raw_rows, list):
        raise ValueError("table_rows must be a list of lists of strings")
    validated: list[list[str]] = []
    for r_idx, row in enumerate(raw_rows):
        if not isinstance(row, list):
            raise ValueError(f"table_rows[{r_idx}] must be a list")
        cells: list[str] = []
        for c_idx, cell in enumerate(row):
            if not isinstance(cell, str):
                raise ValueError(
                    f"table_rows[{r_idx}][{c_idx}] must be a string"
                )
            cells.append(cell)
        validated.append(cells)
    return validated


def validate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an R40-F30 OCR ingestion payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    attachment_name = payload.get("attachment_name")
    if not isinstance(attachment_name, str) or not attachment_name.strip():
        raise ValueError("attachment_name must be a non-empty string")

    mime_type = payload.get("mime_type")
    if mime_type not in ALLOWED_MIME_TYPES:
        allowed = ", ".join(sorted(ALLOWED_MIME_TYPES))
        raise ValueError(f"mime_type must be one of: {allowed}")

    page_count = payload.get("page_count")
    if (
        not isinstance(page_count, int)
        or isinstance(page_count, bool)
        or page_count < 1
    ):
        raise ValueError("page_count must be an integer >= 1")

    raw_conf = payload.get("ocr_confidence", 0.95)
    ocr_confidence = _validate_unit_float(raw_conf, "ocr_confidence")

    words = _validate_words(payload.get("words", []))
    table_rows = _validate_table_rows(payload.get("table_rows"))

    raw_ms = payload.get("measured_ms_per_page", 64.0)
    if not _is_real_number(raw_ms) or float(raw_ms) < 0.0:
        raise ValueError("measured_ms_per_page must be a float >= 0.0")
    measured_ms_per_page = float(raw_ms)

    return {
        "attachment_name": attachment_name.strip(),
        "mime_type": mime_type,
        "page_count": page_count,
        "ocr_confidence": ocr_confidence,
        "words": words,
        "table_rows": table_rows,
        "measured_ms_per_page": measured_ms_per_page,
    }
