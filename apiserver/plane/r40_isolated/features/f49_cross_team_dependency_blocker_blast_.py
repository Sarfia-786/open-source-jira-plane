"""Isolated feature manifest for R40-F49 (cross-team-dependency-blocker-blast-radius)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F49",
    issue_number=91,
    batch_number=10,
    slug="cross-team-dependency-blocker-blast-radius",
    db_table="open_source_jira_plane_blocker_blast_radii_f49",
    canonical_route="/api/v2/open_source_jira_plane/cross-team-dependency-blocker-blast-radius",
    alias_route="/api/v2/r40/blast-radius",
    domain_dir="ai/blast_radius",
)
