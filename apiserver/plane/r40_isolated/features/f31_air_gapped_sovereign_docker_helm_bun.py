"""Isolated feature manifest for R40-F31 (air-gapped-sovereign-docker-helm-bundle)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F31",
    issue_number=87,
    batch_number=7,
    slug="air-gapped-sovereign-docker-helm-bundle",
    db_table="open_source_jira_plane_deployment_release_meta_f31",
    canonical_route="/api/v2/open_source_jira_plane/air-gapped-sovereign-docker-helm-bundle",
    alias_route="/api/v2/r40/sovereign-deploy",
    domain_dir="deploy/sovereign",
)
