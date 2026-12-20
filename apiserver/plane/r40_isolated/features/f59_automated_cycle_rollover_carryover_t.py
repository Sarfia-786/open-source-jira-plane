"""Isolated feature manifest for R40-F59 (automated-cycle-rollover-carryover-taxonomy)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F59",
    issue_number=91,
    batch_number=12,
    slug="automated-cycle-rollover-carryover-taxonomy",
    db_table="open_source_jira_plane_cycle_rollovers_f59",
    canonical_route="/api/v2/open_source_jira_plane/automated-cycle-rollover-carryover-taxonomy",
    alias_route="/api/v2/r40/cycle-rollover",
    domain_dir="ai/cycle_rollover",
)
