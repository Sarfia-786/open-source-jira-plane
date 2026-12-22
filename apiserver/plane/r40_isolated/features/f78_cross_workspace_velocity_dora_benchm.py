"""Isolated feature manifest for R40-F78 (cross-workspace-velocity-dora-benchmarks)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F78",
    issue_number=91,
    batch_number=16,
    slug="cross-workspace-velocity-dora-benchmarks",
    db_table="open_source_jira_plane_dora_benchmarks_f78",
    canonical_route="/api/v2/open_source_jira_plane/cross-workspace-velocity-dora-benchmarks",
    alias_route="/api/v2/r40/dora-benchmarks",
    domain_dir="ai/dora_benchmarks",
)
