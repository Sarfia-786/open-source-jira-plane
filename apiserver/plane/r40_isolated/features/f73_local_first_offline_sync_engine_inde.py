"""Isolated feature manifest for R40-F73 (local-first-offline-sync-engine-indexeddb-crdt)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F73",
    issue_number=91,
    batch_number=15,
    slug="local-first-offline-sync-engine-indexeddb-crdt",
    db_table="open_source_jira_plane_offline_crdt_syncs_f73",
    canonical_route="/api/v2/open_source_jira_plane/local-first-offline-sync-engine-indexeddb-crdt",
    alias_route="/api/v2/r40/offline-crdt-sync",
    domain_dir="ai/offline_crdt_sync",
)
