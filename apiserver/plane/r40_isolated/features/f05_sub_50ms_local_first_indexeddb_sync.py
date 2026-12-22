"""Isolated feature manifest for R40-F05 (sub-50ms-local-first-indexeddb-sync)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F05",
    issue_number=87,
    batch_number=1,
    slug="sub-50ms-local-first-indexeddb-sync",
    db_table="open_source_jira_plane_core_f05_state_f05",
    canonical_route="/open_source_jira_plane/sub-50ms-local-first-indexeddb-sync",
    alias_route="",
    domain_dir="core/sub-50ms",
)
