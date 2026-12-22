"""Isolated feature manifest for R40-F74 (git-branch-commit-preview-url-live-badges)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F74",
    issue_number=91,
    batch_number=15,
    slug="git-branch-commit-preview-url-live-badges",
    db_table="open_source_jira_plane_git_preview_badges_f74",
    canonical_route="/api/v2/open_source_jira_plane/git-branch-commit-preview-url-live-badges",
    alias_route="/api/v2/r40/git-preview-badges",
    domain_dir="ai/git_preview_badges",
)
