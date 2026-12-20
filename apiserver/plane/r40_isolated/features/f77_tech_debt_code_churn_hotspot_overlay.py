"""Isolated feature manifest for R40-F77 (tech-debt-code-churn-hotspot-overlay)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F77",
    issue_number=91,
    batch_number=16,
    slug="tech-debt-code-churn-hotspot-overlay",
    db_table="open_source_jira_plane_tech_debt_churns_f77",
    canonical_route="/api/v2/open_source_jira_plane/tech-debt-code-churn-hotspot-overlay",
    alias_route="/api/v2/r40/tech-debt-churn",
    domain_dir="ai/tech_debt_churn",
)
