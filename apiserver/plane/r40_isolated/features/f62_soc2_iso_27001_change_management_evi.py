"""Isolated feature manifest for R40-F62 (soc2-iso-27001-change-management-evidence-exporter)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F62",
    issue_number=91,
    batch_number=13,
    slug="soc2-iso-27001-change-management-evidence-exporter",
    db_table="open_source_jira_plane_change_evidences_f62",
    canonical_route="/api/v2/open_source_jira_plane/soc2-iso-27001-change-management-evidence-exporter",
    alias_route="/api/v2/r40/change-evidence",
    domain_dir="ai/change_evidence",
)
