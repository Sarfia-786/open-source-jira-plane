"""Isolated feature manifest for R40-F64 (rd-capitalization-asc-350-40-sred-ledger)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F64",
    issue_number=91,
    batch_number=13,
    slug="rd-capitalization-asc-350-40-sred-ledger",
    db_table="open_source_jira_plane_rd_capitalizations_f64",
    canonical_route="/api/v2/open_source_jira_plane/rd-capitalization-asc-350-40-sred-ledger",
    alias_route="/api/v2/r40/rd-capitalization",
    domain_dir="ai/rd_capitalization",
)
