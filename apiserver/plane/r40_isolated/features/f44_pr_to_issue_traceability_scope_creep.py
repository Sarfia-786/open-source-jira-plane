"""Isolated feature manifest for R40-F44 (pr-to-issue-traceability-scope-creep-detector)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F44",
    issue_number=91,
    batch_number=9,
    slug="pr-to-issue-traceability-scope-creep-detector",
    db_table="open_source_jira_plane_scope_creep_audits_f44",
    canonical_route="/api/v2/open_source_jira_plane/pr-to-issue-traceability-scope-creep-detector",
    alias_route="/api/v2/r40/scope-creep",
    domain_dir="ai/scope_creep",
)
