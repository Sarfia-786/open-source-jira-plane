"""Isolated feature manifest for R40-F30 (r34-neural-ocr-r43-attachment-ingestion)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F30",
    issue_number=87,
    batch_number=6,
    slug="r34-neural-ocr-r43-attachment-ingestion",
    db_table="open_source_jira_plane_ocr_extraction_jobs_f30",
    canonical_route="/api/v2/open_source_jira_plane/r34-neural-ocr-r43-attachment-ingestion",
    alias_route="/api/v2/r40/ocr-ingest",
    domain_dir="ingest/ocr",
)
