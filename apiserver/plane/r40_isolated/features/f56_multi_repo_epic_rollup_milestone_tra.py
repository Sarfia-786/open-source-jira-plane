"""Isolated feature manifest for R40-F56 (multi-repo-epic-rollup-milestone-tracker)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F56",
    issue_number=91,
    batch_number=12,
    slug="multi-repo-epic-rollup-milestone-tracker",
    db_table="open_source_jira_plane_epic_rollups_f56",
    canonical_route="/api/v2/open_source_jira_plane/multi-repo-epic-rollup-milestone-tracker",
    alias_route="/api/v2/r40/epic-rollup",
    domain_dir="ai/epic_rollup",
)
