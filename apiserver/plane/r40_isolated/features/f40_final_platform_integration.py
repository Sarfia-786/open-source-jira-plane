"""Isolated feature manifest for R40-F40 (final-platform-integration)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F40",
    issue_number=87,
    batch_number=8,
    slug="final-platform-integration",
    db_table="open_source_jira_plane_platform_integration_manifests_f40",
    canonical_route="/api/v2/open_source_jira_plane/final-platform-integration",
    alias_route="/api/v2/r40/platform-integration",
    domain_dir="platform_integration/kestrel_wave2",
)
