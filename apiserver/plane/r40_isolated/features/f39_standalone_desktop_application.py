"""Isolated feature manifest for R40-F39 (standalone-desktop-application)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F39",
    issue_number=87,
    batch_number=8,
    slug="standalone-desktop-application",
    db_table="open_source_jira_plane_standalone_desktop_mirrors_f39",
    canonical_route="/api/v2/open_source_jira_plane/standalone-desktop-application",
    alias_route="/api/v2/r40/standalone-desktop",
    domain_dir="apps/standalone_desktop",
)
