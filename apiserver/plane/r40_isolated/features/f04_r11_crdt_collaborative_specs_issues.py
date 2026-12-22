"""Isolated feature manifest for R40-F04 (r11-crdt-collaborative-specs-issues)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F04",
    issue_number=87,
    batch_number=1,
    slug="r11-crdt-collaborative-specs-issues",
    db_table="open_source_jira_plane_core_f04_state_f04",
    canonical_route="/open_source_jira_plane/r11-crdt-collaborative-specs-issues",
    alias_route="",
    domain_dir="core/r11",
)
