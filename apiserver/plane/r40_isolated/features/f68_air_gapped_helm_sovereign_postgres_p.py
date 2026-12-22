"""Isolated feature manifest for R40-F68 (air-gapped-helm-sovereign-postgres-partitioning)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F68",
    issue_number=91,
    batch_number=14,
    slug="air-gapped-helm-sovereign-postgres-partitioning",
    db_table="open_source_jira_plane_airgapped_helms_f68",
    canonical_route="/api/v2/open_source_jira_plane/air-gapped-helm-sovereign-postgres-partitioning",
    alias_route="/api/v2/r40/airgapped-helm",
    domain_dir="ai/airgapped_helm",
)
