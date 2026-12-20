"""Isolated feature manifest for R40-F28 (r42-lightrag-multi-hop-context-enrichment)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F28",
    issue_number=87,
    batch_number=6,
    slug="r42-lightrag-multi-hop-context-enrichment",
    db_table="open_source_jira_plane_graph_sync_entities_f28",
    canonical_route="/api/v2/open_source_jira_plane/r42-lightrag-multi-hop-context-enrichment",
    alias_route="/api/v2/r40/graph-rag",
    domain_dir="ai/graph_rag",
)
