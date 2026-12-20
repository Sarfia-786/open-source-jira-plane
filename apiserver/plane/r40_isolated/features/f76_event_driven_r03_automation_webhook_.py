"""Isolated feature manifest for R40-F76 (event-driven-r03-automation-webhook-dlq-bus)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F76",
    issue_number=91,
    batch_number=16,
    slug="event-driven-r03-automation-webhook-dlq-bus",
    db_table="open_source_jira_plane_automation_dlq_buses_f76",
    canonical_route="/api/v2/open_source_jira_plane/event-driven-r03-automation-webhook-dlq-bus",
    alias_route="/api/v2/r40/automation-dlq-bus",
    domain_dir="ai/automation_dlq_bus",
)
