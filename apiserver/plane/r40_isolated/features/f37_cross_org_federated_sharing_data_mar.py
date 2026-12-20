"""Isolated feature manifest for R40-F37 (cross-org-federated-sharing-data-marketplace)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F37",
    issue_number=87,
    batch_number=8,
    slug="cross-org-federated-sharing-data-marketplace",
    db_table="open_source_jira_plane_ecosystem_federation_links_f37",
    canonical_route="/api/v2/open_source_jira_plane/cross-org-federated-sharing-data-marketplace",
    alias_route="/api/v2/r40/federation",
    domain_dir="enterprise/federation",
)
