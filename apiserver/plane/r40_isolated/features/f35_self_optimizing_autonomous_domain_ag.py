"""Isolated feature manifest for R40-F35 (self-optimizing-autonomous-domain-agent-v2)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F35",
    issue_number=87,
    batch_number=7,
    slug="self-optimizing-autonomous-domain-agent-v2",
    db_table="open_source_jira_plane_autonomous_agent_runs_f35",
    canonical_route="/api/v2/open_source_jira_plane/self-optimizing-autonomous-domain-agent-v2",
    alias_route="/api/v2/r40/autonomous-v2",
    domain_dir="ai/autonomous_v2",
)
