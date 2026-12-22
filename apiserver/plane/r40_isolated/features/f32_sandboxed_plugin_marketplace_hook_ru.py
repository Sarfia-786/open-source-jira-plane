"""Isolated feature manifest for R40-F32 (sandboxed-plugin-marketplace-hook-runtime)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F32",
    issue_number=87,
    batch_number=7,
    slug="sandboxed-plugin-marketplace-hook-runtime",
    db_table="open_source_jira_plane_installed_extensions_f32",
    canonical_route="/api/v2/open_source_jira_plane/sandboxed-plugin-marketplace-hook-runtime",
    alias_route="/api/v2/r40/plugin-runtime",
    domain_dir="plugins/runtime",
)
