"""Isolated feature manifest for R40-F51 (probabilistic-monte-carlo-sprint-roadmap-forecaster)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F51",
    issue_number=91,
    batch_number=11,
    slug="probabilistic-monte-carlo-sprint-roadmap-forecaster",
    db_table="open_source_jira_plane_montecarlo_forecasts_f51",
    canonical_route="/api/v2/open_source_jira_plane/probabilistic-monte-carlo-sprint-roadmap-forecaster",
    alias_route="/api/v2/r40/montecarlo-forecaster",
    domain_dir="ai/montecarlo_forecaster",
)
