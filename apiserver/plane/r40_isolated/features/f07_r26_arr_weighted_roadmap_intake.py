"""Isolated feature manifest for R40-F07 (r26-arr-weighted-roadmap-intake)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F07",
    issue_number=87,
    batch_number=2,
    slug="r26-arr-weighted-roadmap-intake",
    db_table="open_source_jira_plane_core_f07_state_f07",
    canonical_route="/api/v2/open_source_jira_plane/r26-arr-weighted-roadmap-intake",
    alias_route="/api/v2/r40/arr-intake",
    domain_dir="core/r26",
)
