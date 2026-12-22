"""Isolated feature manifest for R40-F48 (natural-language-planeql-compiler-saved-views)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F48",
    issue_number=91,
    batch_number=10,
    slug="natural-language-planeql-compiler-saved-views",
    db_table="open_source_jira_plane_planeql_saved_views_f48",
    canonical_route="/api/v2/open_source_jira_plane/natural-language-planeql-compiler-saved-views",
    alias_route="/api/v2/r40/planeql-compiler",
    domain_dir="ai/planeql_compiler",
)
