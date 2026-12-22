"""Isolated feature manifest for R40-F33 (full-i18n-rtl-regional-compliance-pack)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F33",
    issue_number=87,
    batch_number=7,
    slug="full-i18n-rtl-regional-compliance-pack",
    db_table="open_source_jira_plane_i18n_override_bundles_f33",
    canonical_route="/api/v2/open_source_jira_plane/full-i18n-rtl-regional-compliance-pack",
    alias_route="/api/v2/r40/i18n-rtl",
    domain_dir="ux/i18n",
)
