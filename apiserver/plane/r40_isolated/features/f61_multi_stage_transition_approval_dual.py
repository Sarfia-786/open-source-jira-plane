"""Isolated feature manifest for R40-F61 (multi-stage-transition-approval-dual-signoff)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F61",
    issue_number=91,
    batch_number=13,
    slug="multi-stage-transition-approval-dual-signoff",
    db_table="open_source_jira_plane_transition_approvals_f61",
    canonical_route="/api/v2/open_source_jira_plane/multi-stage-transition-approval-dual-signoff",
    alias_route="/api/v2/r40/transition-approval",
    domain_dir="ai/transition_approval",
)
