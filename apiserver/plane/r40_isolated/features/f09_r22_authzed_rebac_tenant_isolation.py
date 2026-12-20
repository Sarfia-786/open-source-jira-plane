"""Isolated feature manifest for R40-F09 (r22-authzed-rebac-tenant-isolation)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F09",
    issue_number=87,
    batch_number=2,
    slug="r22-authzed-rebac-tenant-isolation",
    db_table="open_source_jira_plane_reliability_incidents_f09",
    canonical_route="/api/v2/open_source_jira_plane/r22-authzed-rebac-tenant-isolation",
    alias_route="/api/v2/r40/rebac-isolation",
    domain_dir="auth/rebac",
)
