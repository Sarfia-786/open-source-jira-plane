"""Isolated feature manifest for R40-F67 (custom-work-item-type-state-machine-builder)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F67",
    issue_number=91,
    batch_number=14,
    slug="custom-work-item-type-state-machine-builder",
    db_table="open_source_jira_plane_custom_work_items_f67",
    canonical_route="/api/v2/open_source_jira_plane/custom-work-item-type-state-machine-builder",
    alias_route="/api/v2/r40/custom-work-item",
    domain_dir="ai/custom_work_item",
)
