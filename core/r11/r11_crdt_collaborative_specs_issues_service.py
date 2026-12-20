"""Service orchestration for R11 CRDT Collaborative Specs & Issues."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from core.r11.r11_crdt_collaborative_specs_issues_adapter import (
    LWWSpecCRDT,
    StructuredSpanExtractor,
)
from core.r11.r11_crdt_collaborative_specs_issues_schema import (
    EVENT_TYPE,
    CRDTValidationError,
    validate_crdt_payload,
)

FEATURE_ID = "R40-F04"
_GENESIS_AUDIT_HASH = "0" * 64


def _canonical_json(data: Any) -> str:
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class CRDTSpecCollaborationService:
    """Coordinates CRDT spec merging, span extraction, and audit chaining."""

    def __init__(
        self,
        *,
        extractor: StructuredSpanExtractor | None = None,
        initial_audit_hash: str = _GENESIS_AUDIT_HASH,
    ) -> None:
        self._extractor = extractor or StructuredSpanExtractor()
        self._last_audit_checksum = initial_audit_hash
        self._idempotency_store: dict[
            tuple[str, str], tuple[str, dict[str, Any]]
        ] = {}

    @property
    def last_audit_checksum(self) -> str:
        """Return the latest chained SHA-256 audit checksum."""
        return self._last_audit_checksum

    @staticmethod
    def _validate_execution_context(
        tenant_id: str,
        idempotency_key: str,
        version: int,
    ) -> tuple[str, str]:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise CRDTValidationError(
                "Field 'tenant_id' must be a non-empty string.",
                code="INVALID_TENANT_ID",
            )
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise CRDTValidationError(
                "Field 'idempotency_key' must be a non-empty string.",
                code="INVALID_IDEMPOTENCY_KEY",
            )
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or (version < 1)
        ):
            raise CRDTValidationError(
                "Field 'version' must be a positive integer.",
                code="INVALID_VERSION",
            )
        return tenant_id.strip(), idempotency_key.strip()

    def execute_merge_and_extract(
        self,
        tenant_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        version: int = 1,
    ) -> dict[str, Any]:
        """Validate payload, merge CRDT ops, extract spans, and chain audit."""
        clean_tenant, clean_key = self._validate_execution_context(
            tenant_id, idempotency_key, version
        )
        request = validate_crdt_payload(payload)

        canonical_payload = _canonical_json(
            {
                "schema_version": request.schema_version,
                "doc_id": request.doc_id,
                "title": request.title,
                "webhook_url": request.webhook_url,
                "ops": [
                    {
                        "block_id": op.block_id,
                        "replica_id": op.replica_id,
                        "hlc_ts": op.hlc_ts,
                        "content": op.content,
                        "deleted": op.deleted,
                    }
                    for op in request.ops
                ],
            }
        )
        payload_hash = _sha256_hex(canonical_payload)

        cache_key = (clean_tenant, clean_key)
        cached = self._idempotency_store.get(cache_key)
        if cached is not None:
            cached_hash, cached_result = cached
            if cached_hash != payload_hash:
                raise CRDTValidationError(
                    "Idempotency key reused with a different payload.",
                    code="IDEMPOTENCY_CONFLICT",
                    http_status=409,
                )
            return dict(cached_result)

        merge_result = LWWSpecCRDT.merge_ops(request.ops)
        spans = self._extractor.extract(merge_result.merged_text)
        confidence_avg = (
            round(sum(s.confidence for s in spans) / len(spans), 4)
            if spans
            else 0.0
        )

        merged_blocks_payload = [
            block.to_dict() for block in merge_result.merged_blocks
        ]
        tombstones_payload = list(merge_result.tombstones)
        extracted_spans_payload = [span.to_dict() for span in spans]

        audit_material = _canonical_json(
            {
                "prev_audit_checksum": self._last_audit_checksum,
                "tenant_id": clean_tenant,
                "idempotency_key": clean_key,
                "version": version,
                "feature_id": FEATURE_ID,
                "doc_id": request.doc_id,
                "payload_hash": payload_hash,
                "merged_blocks": merged_blocks_payload,
                "tombstones": tombstones_payload,
                "extracted_spans": extracted_spans_payload,
            }
        )
        audit_checksum = _sha256_hex(audit_material)
        self._last_audit_checksum = audit_checksum

        result: dict[str, Any] = {
            "schema_version": request.schema_version,
            "feature_id": FEATURE_ID,
            "doc_id": request.doc_id,
            "title": request.title,
            "merged_blocks": merged_blocks_payload,
            "tombstones": tombstones_payload,
            "extracted_spans": extracted_spans_payload,
            "confidence_avg": confidence_avg,
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
            "event_type": EVENT_TYPE,
        }
        self._idempotency_store[cache_key] = (payload_hash, dict(result))
        return result


def execute_merge_and_extract(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Stateless module-level entrypoint delegating to CRDTSpecCollaborationService."""
    service = CRDTSpecCollaborationService()
    return service.execute_merge_and_extract(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
    )
