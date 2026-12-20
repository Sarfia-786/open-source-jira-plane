"""Isolated feature manifest for R40-F19 (zero-friction-importer-interactive-templates)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F19",
    issue_number=87,
    batch_number=4,
    slug="zero-friction-importer-interactive-templates",
    db_table="open_source_jira_plane_onboarding_progress_f19",
    canonical_route="/api/v2/open_source_jira_plane/zero-friction-importer-interactive-templates",
    alias_route="/api/v2/r40/importer-templates",
    domain_dir="ux/onboarding",
)
