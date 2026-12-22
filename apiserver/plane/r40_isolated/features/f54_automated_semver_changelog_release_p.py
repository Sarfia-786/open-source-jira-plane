"""Isolated feature manifest for R40-F54 (automated-semver-changelog-release-publisher)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F54",
    issue_number=91,
    batch_number=11,
    slug="automated-semver-changelog-release-publisher",
    db_table="open_source_jira_plane_semver_changelogs_f54",
    canonical_route="/api/v2/open_source_jira_plane/automated-semver-changelog-release-publisher",
    alias_route="/api/v2/r40/semver-changelog",
    domain_dir="ai/semver_changelog",
)
