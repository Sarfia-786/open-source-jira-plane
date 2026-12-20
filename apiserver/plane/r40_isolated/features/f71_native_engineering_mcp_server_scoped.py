"""Isolated feature manifest for R40-F71 (native-engineering-mcp-server-scoped-token-vault)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F71",
    issue_number=91,
    batch_number=15,
    slug="native-engineering-mcp-server-scoped-token-vault",
    db_table="open_source_jira_plane_mcp_token_vaults_f71",
    canonical_route="/api/v2/open_source_jira_plane/native-engineering-mcp-server-scoped-token-vault",
    alias_route="/api/v2/r40/mcp-token-vault",
    domain_dir="ai/mcp_token_vault",
)
