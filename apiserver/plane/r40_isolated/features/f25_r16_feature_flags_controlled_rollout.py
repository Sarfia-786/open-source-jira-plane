"""Isolated feature manifest for R40-F25 (r16-feature-flags-controlled-rollout-sdk)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F25",
    issue_number=87,
    batch_number=5,
    slug="r16-feature-flags-controlled-rollout-sdk",
    db_table="open_source_jira_plane_experiment_assignments_f25",
    canonical_route="/api/v2/open_source_jira_plane/r16-feature-flags-controlled-rollout-sdk",
    alias_route="/api/v2/r40/feature-flags",
    domain_dir="flags/growthbook",
)
