"""Isolated feature manifest for R40-F65 (immutable-field-level-audit-log-s3-r2-worm-sink)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F65",
    issue_number=91,
    batch_number=13,
    slug="immutable-field-level-audit-log-s3-r2-worm-sink",
    db_table="open_source_jira_plane_worm_audit_logs_f65",
    canonical_route="/api/v2/open_source_jira_plane/immutable-field-level-audit-log-s3-r2-worm-sink",
    alias_route="/api/v2/r40/worm-audit-log",
    domain_dir="ai/worm_audit_log",
)
