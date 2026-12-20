"""Isolated feature manifest for R40-F69 (public-intake-portal-deduplicated-feature-voting)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F69",
    issue_number=91,
    batch_number=14,
    slug="public-intake-portal-deduplicated-feature-voting",
    db_table="open_source_jira_plane_public_intake_votings_f69",
    canonical_route="/api/v2/open_source_jira_plane/public-intake-portal-deduplicated-feature-voting",
    alias_route="/api/v2/r40/public-intake-voting",
    domain_dir="ai/public_intake_voting",
)
