"""Isolated feature manifest for R40-F24 (r01-deterministic-pdf-branded-report-export)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F24",
    issue_number=87,
    batch_number=5,
    slug="r01-deterministic-pdf-branded-report-export",
    db_table="open_source_jira_plane_document_export_jobs_f24",
    canonical_route="/api/v2/open_source_jira_plane/r01-deterministic-pdf-branded-report-export",
    alias_route="/api/v2/r40/pdf-export",
    domain_dir="export/pdf",
)
