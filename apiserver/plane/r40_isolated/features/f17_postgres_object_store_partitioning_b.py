"""Isolated feature manifest for R40-F17 (postgres-object-store-partitioning-backup)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F17",
    issue_number=87,
    batch_number=4,
    slug="postgres-object-store-partitioning-backup",
    db_table="open_source_jira_plane_storage_partition_catalog_f17",
    canonical_route="/api/v2/open_source_jira_plane/postgres-object-store-partitioning-backup",
    alias_route="/api/v2/r40/storage-partitioning",
    domain_dir="db/storage",
)
