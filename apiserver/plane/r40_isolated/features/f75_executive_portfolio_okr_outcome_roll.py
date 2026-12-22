"""Isolated feature manifest for R40-F75 (executive-portfolio-okr-outcome-rollup)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F75",
    issue_number=91,
    batch_number=15,
    slug="executive-portfolio-okr-outcome-rollup",
    db_table="open_source_jira_plane_exec_okr_rollups_f75",
    canonical_route="/api/v2/open_source_jira_plane/executive-portfolio-okr-outcome-rollup",
    alias_route="/api/v2/r40/exec-okr-rollup",
    domain_dir="ai/exec_okr_rollup",
)
