"""Isolated feature manifest for R40-F70 (fine-grained-rebac-issue-field-level-acls)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F70",
    issue_number=91,
    batch_number=14,
    slug="fine-grained-rebac-issue-field-level-acls",
    db_table="open_source_jira_plane_rebac_field_acls_f70",
    canonical_route="/api/v2/open_source_jira_plane/fine-grained-rebac-issue-field-level-acls",
    alias_route="/api/v2/r40/rebac-field-acl",
    domain_dir="ai/rebac_field_acl",
)
