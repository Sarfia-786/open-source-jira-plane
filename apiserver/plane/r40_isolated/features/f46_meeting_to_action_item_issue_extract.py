"""Isolated feature manifest for R40-F46 (meeting-to-action-item-issue-extractor)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F46",
    issue_number=91,
    batch_number=10,
    slug="meeting-to-action-item-issue-extractor",
    db_table="open_source_jira_plane_meeting_action_items_f46",
    canonical_route="/api/v2/open_source_jira_plane/meeting-to-action-item-issue-extractor",
    alias_route="/api/v2/r40/meeting-extractor",
    domain_dir="ai/meeting_extractor",
)
