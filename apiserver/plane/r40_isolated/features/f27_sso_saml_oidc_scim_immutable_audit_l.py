"""Isolated feature manifest for R40-F27 (sso-saml-oidc-scim-immutable-audit-log)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F27",
    issue_number=87,
    batch_number=6,
    slug="sso-saml-oidc-scim-immutable-audit-log",
    db_table="open_source_jira_plane_enterprise_scim_sync_f27",
    canonical_route="/api/v2/open_source_jira_plane/sso-saml-oidc-scim-immutable-audit-log",
    alias_route="/api/v2/r40/sso-scim",
    domain_dir="enterprise/sso",
)
