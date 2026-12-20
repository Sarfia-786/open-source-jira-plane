"""Isolated feature manifest for R40-F13 (r03-cloudevents-durable-workflow-bridge)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F13",
    issue_number=87,
    batch_number=3,
    slug="r03-cloudevents-durable-workflow-bridge",
    db_table="open_source_jira_plane_cloudevents_outbox_f13",
    canonical_route="/api/v2/open_source_jira_plane/r03-cloudevents-durable-workflow-bridge",
    alias_route="/api/v2/r40/cloudevents-bridge",
    domain_dir="integrations/n8n",
)
