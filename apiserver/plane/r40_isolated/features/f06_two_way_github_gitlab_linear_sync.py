"""Isolated feature manifest for R40-F06 (two-way-github-gitlab-linear-sync)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F06",
    issue_number=87,
    batch_number=2,
    slug="two-way-github-gitlab-linear-sync",
    db_table="open_source_jira_plane_core_f06_state_f06",
    canonical_route="/api/v2/open_source_jira_plane/two-way-github-gitlab-linear-sync",
    alias_route="/api/v2/r40/two-way-sync",
    domain_dir="core/two-way",
)
