"""Deterministic HTML/AST serializer and digest adapter for R40-F24."""

from __future__ import annotations

import hashlib
import html
import json
from typing import Any

from export.pdf.r01_deterministic_pdf_branded_report_export_schema import (
    PdfExportRequest,
)


def _canonical_json(data: Any) -> bytes:
    """Serialize data deterministically to UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _count_ast_nodes(node: dict[str, Any]) -> int:
    """Count total nodes in the structured document AST recursively."""
    total = 1
    for child in node.get("children", ()):
        total += _count_ast_nodes(child)
    return total


def build_deterministic_html_and_ast(
    req: PdfExportRequest,
) -> tuple[str, dict[str, Any], int]:
    """Serialize request into XSS-safe deterministic HTML and document AST."""
    esc_title = html.escape(req.report_title, quote=True)
    esc_brand = html.escape(req.brand_name, quote=True)
    esc_profile = html.escape(req.pdfa_profile, quote=True)
    esc_watermark = html.escape(req.watermark, quote=True)

    section_nodes: list[dict[str, Any]] = []
    section_html_parts: list[str] = []

    for index, section in enumerate(req.sections):
        esc_heading = html.escape(section.heading, quote=True)
        esc_body = html.escape(section.body, quote=True)
        section_nodes.append(
            {
                "type": "section",
                "index": index,
                "children": [
                    {"type": "heading", "text": esc_heading},
                    {"type": "paragraph", "text": esc_body},
                ],
            }
        )
        section_html_parts.append(
            f'<section data-index="{index}">'
            f"<h2>{esc_heading}</h2>"
            f"<p>{esc_body}</p>"
            "</section>"
        )

    header_children: list[dict[str, Any]] = [
        {"type": "brand", "text": esc_brand},
        {"type": "title", "text": esc_title},
    ]
    watermark_html = ""
    if esc_watermark:
        header_children.append({"type": "watermark", "text": esc_watermark})
        watermark_html = f'<div class="watermark">{esc_watermark}</div>'

    ast: dict[str, Any] = {
        "type": "document",
        "pdfa_profile": esc_profile,
        "children": [
            {"type": "header", "children": header_children},
            *section_nodes,
        ],
    }
    ast_node_count = _count_ast_nodes(ast)

    sections_markup = "".join(section_html_parts)
    html_content = (
        "<!DOCTYPE html>"
        f'<html lang="en" data-pdfa="{esc_profile}">'
        "<head>"
        '<meta charset="utf-8">'
        f"<title>{esc_title}</title>"
        "</head>"
        "<body>"
        f'<header><span class="brand">{esc_brand}</span>'
        f"<h1>{esc_title}</h1>{watermark_html}</header>"
        f"<main>{sections_markup}</main>"
        "</body>"
        "</html>"
    )
    return html_content, ast, ast_node_count


def compute_artifact_sha256(
    *,
    html_content: str,
    pdfa_profile: str,
    output_format: str,
) -> str:
    """Compute deterministic SHA-256 digest over HTML and PDF/A metadata."""
    canonical = _canonical_json(
        {
            "html": html_content,
            "output_format": output_format,
            "pdfa_profile": pdfa_profile,
        }
    )
    return hashlib.sha256(canonical).hexdigest()


def compute_payload_hash(payload: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical payload JSON."""
    return hashlib.sha256(_canonical_json(payload)).hexdigest()
