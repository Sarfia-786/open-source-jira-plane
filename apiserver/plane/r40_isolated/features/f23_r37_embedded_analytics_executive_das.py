"""Isolated feature manifest for R40-F23 (r37-embedded-analytics-executive-dashboards)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F23",
    issue_number=87,
    batch_number=5,
    slug="r37-embedded-analytics-executive-dashboards",
    db_table="open_source_jira_plane_report_schedules_f23",
    canonical_route="/api/v2/open_source_jira_plane/r37-embedded-analytics-executive-dashboards",
    alias_route="/api/v2/r40/bi-embed",
    domain_dir="analytics/bi",
)
