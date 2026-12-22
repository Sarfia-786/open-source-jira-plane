"""Isolated feature manifest for R40-F16 (frozen-v1-0-openapi-grpc-typed-client-sdks)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F16",
    issue_number=87,
    batch_number=4,
    slug="frozen-v1-0-openapi-grpc-typed-client-sdks",
    db_table="open_source_jira_plane_api_key_grants_f16",
    canonical_route="/api/v2/open_source_jira_plane/frozen-v1-0-openapi-grpc-typed-client-sdks",
    alias_route="/api/v2/r40/frozen-sdk-v1",
    domain_dir="sdk/v1",
)
