"""Adapter interface for R40-F30 Neural OCR & Attachment Ingestion."""

from typing import Any

from ingest.ocr.r34_neural_ocr_r43_attachment_ingestion_service import (
    process_ocr_ingestion,
)


class R34NeuralOcrIngestionAdapter:
    """Layer 2 adapter exposing R40-F30 OCR ingestion execution."""

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate identifiers and run R40-F30 OCR ingestion."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise ValueError("actor_id must be a non-empty string")
        return process_ocr_ingestion(
            tenant_id=tenant_id.strip(),
            actor_id=actor_id.strip(),
            payload=payload,
        )


def execute_r40_f30(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Module-level entry point for R40-F30 OCR ingestion."""
    adapter = R34NeuralOcrIngestionAdapter()
    return adapter.execute(tenant_id, actor_id, payload)
