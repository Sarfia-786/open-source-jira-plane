"""Isolated feature manifest for R40-F66 (jira-linear-shortcut-shadow-sync-migrator)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F66",
    issue_number=91,
    batch_number=14,
    slug="jira-linear-shortcut-shadow-sync-migrator",
    db_table="open_source_jira_plane_shadow_migrators_f66",
    canonical_route="/api/v2/open_source_jira_plane/jira-linear-shortcut-shadow-sync-migrator",
    alias_route="/api/v2/r40/shadow-migrator",
    domain_dir="ai/shadow_migrator",
)
