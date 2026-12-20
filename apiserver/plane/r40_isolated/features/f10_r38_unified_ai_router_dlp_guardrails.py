"""Isolated feature manifest for R40-F10 (r38-unified-ai-router-dlp-guardrails)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F10",
    issue_number=87,
    batch_number=2,
    slug="r38-unified-ai-router-dlp-guardrails",
    db_table="open_source_jira_plane_ai_routing_traces_f10",
    canonical_route="/api/v2/open_source_jira_plane/r38-unified-ai-router-dlp-guardrails",
    alias_route="/api/v2/r40/ai-router-dlp",
    domain_dir="ai/router",
)
