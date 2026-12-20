"""Isolated feature manifest for R40-F36 (active-active-multi-region-geo-replication)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F36",
    issue_number=87,
    batch_number=8,
    slug="active-active-multi-region-geo-replication",
    db_table="open_source_jira_plane_regional_shard_directory_f36",
    canonical_route="/api/v2/open_source_jira_plane/active-active-multi-region-geo-replication",
    alias_route="/api/v2/r40/multi-region",
    domain_dir="infra/multi_region",
)
