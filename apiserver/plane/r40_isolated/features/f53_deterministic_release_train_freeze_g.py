"""Isolated feature manifest for R40-F53 (deterministic-release-train-freeze-gatekeeper)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F53",
    issue_number=91,
    batch_number=11,
    slug="deterministic-release-train-freeze-gatekeeper",
    db_table="open_source_jira_plane_release_gatekeepers_f53",
    canonical_route="/api/v2/open_source_jira_plane/deterministic-release-train-freeze-gatekeeper",
    alias_route="/api/v2/r40/release-gatekeeper",
    domain_dir="ai/release_gatekeeper",
)
