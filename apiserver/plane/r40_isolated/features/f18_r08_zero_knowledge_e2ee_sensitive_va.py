"""Isolated feature manifest for R40-F18 (r08-zero-knowledge-e2ee-sensitive-vault-mode)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F18",
    issue_number=87,
    batch_number=4,
    slug="r08-zero-knowledge-e2ee-sensitive-vault-mode",
    db_table="open_source_jira_plane_security_audit_ledger_f18",
    canonical_route="/api/v2/open_source_jira_plane/r08-zero-knowledge-e2ee-sensitive-vault-mode",
    alias_route="/api/v2/r40/e2ee-vault",
    domain_dir="security/e2ee",
)
