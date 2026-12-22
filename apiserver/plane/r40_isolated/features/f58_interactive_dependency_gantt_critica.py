"""Isolated feature manifest for R40-F58 (interactive-dependency-gantt-critical-path-simulator)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F58",
    issue_number=91,
    batch_number=12,
    slug="interactive-dependency-gantt-critical-path-simulator",
    db_table="open_source_jira_plane_dependency_gantts_f58",
    canonical_route="/api/v2/open_source_jira_plane/interactive-dependency-gantt-critical-path-simulator",
    alias_route="/api/v2/r40/dependency-gantt",
    domain_dir="ai/dependency_gantt",
)
