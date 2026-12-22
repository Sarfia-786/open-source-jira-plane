"""Isolated feature manifest for R40-F02 (r22-fine-grained-rebac-permissions)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F02",
    issue_number=87,
    batch_number=1,
    slug="r22-fine-grained-rebac-permissions",
    db_table="open_source_jira_plane_core_f02_state_f02",
    canonical_route="/open_source_jira_plane/r22-fine-grained-rebac-permissions",
    alias_route="",
    domain_dir="core/r22",
)
