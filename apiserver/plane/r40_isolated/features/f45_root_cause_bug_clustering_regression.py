"""Isolated feature manifest for R40-F45 (root-cause-bug-clustering-regression-lineage)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F45",
    issue_number=91,
    batch_number=9,
    slug="root-cause-bug-clustering-regression-lineage",
    db_table="open_source_jira_plane_regression_lineages_f45",
    canonical_route="/api/v2/open_source_jira_plane/root-cause-bug-clustering-regression-lineage",
    alias_route="/api/v2/r40/regression-lineage",
    domain_dir="ai/regression_lineage",
)
