"""Isolated feature manifest for R40-F80 (autonomous-natural-language-ai-execution)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F80",
    issue_number=91,
    batch_number=16,
    slug="autonomous-natural-language-ai-execution",
    db_table="open_source_jira_plane_autonomous_nl_executors_f80",
    canonical_route="/api/v2/open_source_jira_plane/autonomous-natural-language-ai-execution",
    alias_route="/api/v2/r40/autonomous-nl-executor",
    domain_dir="ai/autonomous_nl_executor",
)
