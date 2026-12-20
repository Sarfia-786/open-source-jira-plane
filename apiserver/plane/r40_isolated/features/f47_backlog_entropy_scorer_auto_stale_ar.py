"""Isolated feature manifest for R40-F47 (backlog-entropy-scorer-auto-stale-archiver)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F47",
    issue_number=91,
    batch_number=10,
    slug="backlog-entropy-scorer-auto-stale-archiver",
    db_table="open_source_jira_plane_backlog_entropy_scores_f47",
    canonical_route="/api/v2/open_source_jira_plane/backlog-entropy-scorer-auto-stale-archiver",
    alias_route="/api/v2/r40/backlog-entropy",
    domain_dir="ai/backlog_entropy",
)
