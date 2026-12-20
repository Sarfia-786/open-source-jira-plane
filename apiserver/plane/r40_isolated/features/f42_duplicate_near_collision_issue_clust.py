"""Isolated feature manifest for R40-F42 (duplicate-near-collision-issue-clusterer)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F42",
    issue_number=91,
    batch_number=9,
    slug="duplicate-near-collision-issue-clusterer",
    db_table="open_source_jira_plane_duplicate_clusters_f42",
    canonical_route="/api/v2/open_source_jira_plane/duplicate-near-collision-issue-clusterer",
    alias_route="/api/v2/r40/dupe-clusterer",
    domain_dir="ai/dupe_clusterer",
)
