"""Isolated feature manifest for R40-F79 (open-weight-ai-model-research)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F79",
    issue_number=91,
    batch_number=16,
    slug="open-weight-ai-model-research",
    db_table="open_source_jira_plane_open_weight_ai_routers_f79",
    canonical_route="/api/v2/open_source_jira_plane/open-weight-ai-model-research",
    alias_route="/api/v2/r40/open-weight-ai-router",
    domain_dir="ai/open_weight_ai_router",
)
