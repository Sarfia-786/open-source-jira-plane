"""Isolated feature manifest for R40-F52 (holiday-ooo-aware-capacity-burnout-guardrail)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F52",
    issue_number=91,
    batch_number=11,
    slug="holiday-ooo-aware-capacity-burnout-guardrail",
    db_table="open_source_jira_plane_capacity_guardrails_f52",
    canonical_route="/api/v2/open_source_jira_plane/holiday-ooo-aware-capacity-burnout-guardrail",
    alias_route="/api/v2/r40/capacity-guardrail",
    domain_dir="ai/capacity_guardrail",
)
