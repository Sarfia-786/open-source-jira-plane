"""Isolated feature manifest for R40-F72 (bidirectional-r21-chatwoot-support-to-bug-bridge)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F72",
    issue_number=91,
    batch_number=15,
    slug="bidirectional-r21-chatwoot-support-to-bug-bridge",
    db_table="open_source_jira_plane_chatwoot_bridges_f72",
    canonical_route="/api/v2/open_source_jira_plane/bidirectional-r21-chatwoot-support-to-bug-bridge",
    alias_route="/api/v2/r40/chatwoot-bridge",
    domain_dir="ai/chatwoot_bridge",
)
