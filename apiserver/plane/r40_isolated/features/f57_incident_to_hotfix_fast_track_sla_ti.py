"""Isolated feature manifest for R40-F57 (incident-to-hotfix-fast-track-sla-timer)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F57",
    issue_number=91,
    batch_number=12,
    slug="incident-to-hotfix-fast-track-sla-timer",
    db_table="open_source_jira_plane_incident_fasttracks_f57",
    canonical_route="/api/v2/open_source_jira_plane/incident-to-hotfix-fast-track-sla-timer",
    alias_route="/api/v2/r40/incident-fasttrack",
    domain_dir="ai/incident_fasttrack",
)
