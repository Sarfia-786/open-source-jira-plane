"""Isolated feature manifest for R40-F01 (test-suite-expansion-16-2-000)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F01",
    issue_number=87,
    batch_number=1,
    slug="test-suite-expansion-16-2-000",
    db_table="open_source_jira_plane_core_f01_state_f01",
    canonical_route="/open_source_jira_plane/test-suite-expansion-16-2-000",
    alias_route="",
    domain_dir="core/test",
)
