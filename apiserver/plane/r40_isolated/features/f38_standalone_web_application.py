"""Isolated feature manifest for R40-F38 (standalone-web-application)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F38",
    issue_number=87,
    batch_number=8,
    slug="standalone-web-application",
    db_table="open_source_jira_plane_standalone_web_deployments_f38",
    canonical_route="/api/v2/open_source_jira_plane/standalone-web-application",
    alias_route="/api/v2/r40/standalone-web",
    domain_dir="apps/standalone_web",
)
