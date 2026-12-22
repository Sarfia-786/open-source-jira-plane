"""Isolated feature manifest for R40-F63 (external-agency-vendor-scoped-sub-workspace)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F63",
    issue_number=91,
    batch_number=13,
    slug="external-agency-vendor-scoped-sub-workspace",
    db_table="open_source_jira_plane_vendor_subworkspaces_f63",
    canonical_route="/api/v2/open_source_jira_plane/external-agency-vendor-scoped-sub-workspace",
    alias_route="/api/v2/r40/vendor-subworkspace",
    domain_dir="ai/vendor_subworkspace",
)
