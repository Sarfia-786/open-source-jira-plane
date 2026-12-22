"""Isolated feature manifest for R40-F12 (typed-mcp-server-tool-schema-contract)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F12",
    issue_number=87,
    batch_number=3,
    slug="typed-mcp-server-tool-schema-contract",
    db_table="open_source_jira_plane_mcp_tool_invocations_f12",
    canonical_route="/api/v2/open_source_jira_plane/typed-mcp-server-tool-schema-contract",
    alias_route="/api/v2/r40/mcp-gateway",
    domain_dir="api/mcp",
)
