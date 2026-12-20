"""Isolated feature manifest for R40-F55 (feature-flag-rollout-stage-issue-coupler)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F55",
    issue_number=91,
    batch_number=11,
    slug="feature-flag-rollout-stage-issue-coupler",
    db_table="open_source_jira_plane_flag_issue_couplings_f55",
    canonical_route="/api/v2/open_source_jira_plane/feature-flag-rollout-stage-issue-coupler",
    alias_route="/api/v2/r40/flag-coupler",
    domain_dir="ai/flag_coupler",
)
