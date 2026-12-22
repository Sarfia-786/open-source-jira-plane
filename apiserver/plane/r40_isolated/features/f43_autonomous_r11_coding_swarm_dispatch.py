"""Isolated feature manifest for R40-F43 (autonomous-r11-coding-swarm-dispatcher-budget-gate)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F43",
    issue_number=91,
    batch_number=9,
    slug="autonomous-r11-coding-swarm-dispatcher-budget-gate",
    db_table="open_source_jira_plane_swarm_dispatches_f43",
    canonical_route="/api/v2/open_source_jira_plane/autonomous-r11-coding-swarm-dispatcher-budget-gate",
    alias_route="/api/v2/r40/swarm-dispatcher",
    domain_dir="ai/swarm_dispatcher",
)
