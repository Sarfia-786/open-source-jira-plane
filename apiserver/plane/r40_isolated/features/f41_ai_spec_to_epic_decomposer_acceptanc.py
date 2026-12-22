"""Isolated feature manifest for R40-F41 (ai-spec-to-epic-decomposer-acceptance-criteria)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F41",
    issue_number=91,
    batch_number=9,
    slug="ai-spec-to-epic-decomposer-acceptance-criteria",
    db_table="open_source_jira_plane_spec_decompositions_f41",
    canonical_route="/api/v2/open_source_jira_plane/ai-spec-to-epic-decomposer-acceptance-criteria",
    alias_route="/api/v2/r40/spec-decomposer",
    domain_dir="ai/spec_decomposer",
)
