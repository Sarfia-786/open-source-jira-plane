"""Isolated feature manifest for R40-F15 (automated-contract-load-regression-ci-suite)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F15",
    issue_number=87,
    batch_number=3,
    slug="automated-contract-load-regression-ci-suite",
    db_table="open_source_jira_plane_ci_quality_snapshots_f15",
    canonical_route="/api/v2/open_source_jira_plane/automated-contract-load-regression-ci-suite",
    alias_route="/api/v2/r40/ci-quality-suite",
    domain_dir="tests/ci-suite",
)
