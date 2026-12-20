"""Isolated feature manifest for R40-F22 (r11-crdt-multiplayer-co-editing-presence)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F22",
    issue_number=87,
    batch_number=5,
    slug="r11-crdt-multiplayer-co-editing-presence",
    db_table="open_source_jira_plane_collab_crdt_snapshots_f22",
    canonical_route="/api/v2/open_source_jira_plane/r11-crdt-multiplayer-co-editing-presence",
    alias_route="/api/v2/r40/crdt-presence",
    domain_dir="collab/crdt",
)
