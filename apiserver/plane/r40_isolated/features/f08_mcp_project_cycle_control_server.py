"""Isolated feature manifest for R40-F08 (mcp-project-cycle-control-server)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F08",
    issue_number=87,
    batch_number=2,
    slug="mcp-project-cycle-control-server",
    db_table="open_source_jira_plane_core_f08_state_f08",
    canonical_route="/api/v2/open_source_jira_plane/mcp-project-cycle-control-server",
    alias_route="/api/v2/r40/mcp-control",
    domain_dir="core/mcp",
)
