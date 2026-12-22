"""Isolated feature manifest for R40-F14 (r24-hybrid-lexical-vector-search-adapter)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F14",
    issue_number=87,
    batch_number=3,
    slug="r24-hybrid-lexical-vector-search-adapter",
    db_table="open_source_jira_plane_search_sync_checkpoints_f14",
    canonical_route="/api/v2/open_source_jira_plane/r24-hybrid-lexical-vector-search-adapter",
    alias_route="/api/v2/r40/hybrid-search",
    domain_dir="search/meili",
)
