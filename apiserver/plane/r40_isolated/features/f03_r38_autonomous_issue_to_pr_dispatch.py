"""Isolated feature manifest for R40-F03 (r38-autonomous-issue-to-pr-dispatch)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F03",
    issue_number=87,
    batch_number=1,
    slug="r38-autonomous-issue-to-pr-dispatch",
    db_table="open_source_jira_plane_core_f03_state_f03",
    canonical_route="/open_source_jira_plane/r38-autonomous-issue-to-pr-dispatch",
    alias_route="",
    domain_dir="core/r38",
)
