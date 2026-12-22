"""Public exports for Feature R40-F04 (R11 CRDT Collaborative Specs)."""

from __future__ import annotations

from core.r11.r11_crdt_collaborative_specs_issues_adapter import (
    CRDTMergeResult,
    ExtractedSpan,
    LWWSpecCRDT,
    MergedBlock,
    StructuredSpanExtractor,
)
from core.r11.r11_crdt_collaborative_specs_issues_schema import (
    ENDPOINT_PATH,
    ENTITY_TABLE,
    EVENT_TYPE,
    MAX_BLOCKS,
    SCHEMA_VERSION,
    CRDTBlockOp,
    CRDTSpecRequest,
    CRDTValidationError,
    validate_crdt_payload,
)
from core.r11.r11_crdt_collaborative_specs_issues_service import (
    FEATURE_ID,
    CRDTSpecCollaborationService,
)

__all__ = [
    "CRDTBlockOp",
    "CRDTMergeResult",
    "CRDTSpecCollaborationService",
    "CRDTSpecRequest",
    "CRDTValidationError",
    "ENDPOINT_PATH",
    "ENTITY_TABLE",
    "EVENT_TYPE",
    "ExtractedSpan",
    "FEATURE_ID",
    "LWWSpecCRDT",
    "MAX_BLOCKS",
    "MergedBlock",
    "SCHEMA_VERSION",
    "StructuredSpanExtractor",
    "validate_crdt_payload",
]
