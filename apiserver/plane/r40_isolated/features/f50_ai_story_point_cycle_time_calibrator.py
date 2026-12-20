"""Isolated feature manifest for R40-F50 (ai-story-point-cycle-time-calibrator)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F50",
    issue_number=91,
    batch_number=10,
    slug="ai-story-point-cycle-time-calibrator",
    db_table="open_source_jira_plane_velocity_calibrations_f50",
    canonical_route="/api/v2/open_source_jira_plane/ai-story-point-cycle-time-calibrator",
    alias_route="/api/v2/r40/velocity-calibrator",
    domain_dir="ai/velocity_calibrator",
)
