"""Isolated feature manifest for R40-F26 (r25-branded-email-edge-inbound-reply-pipe)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F26",
    issue_number=87,
    batch_number=6,
    slug="r25-branded-email-edge-inbound-reply-pipe",
    db_table="open_source_jira_plane_comms_delivery_log_f26",
    canonical_route="/api/v2/open_source_jira_plane/r25-branded-email-edge-inbound-reply-pipe",
    alias_route="/api/v2/r40/email-edge",
    domain_dir="comms/email",
)
