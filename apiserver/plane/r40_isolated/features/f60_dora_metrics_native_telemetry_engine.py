"""Isolated feature manifest for R40-F60 (dora-metrics-native-telemetry-engine)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F60",
    issue_number=91,
    batch_number=12,
    slug="dora-metrics-native-telemetry-engine",
    db_table="open_source_jira_plane_dora_telemetries_f60",
    canonical_route="/api/v2/open_source_jira_plane/dora-metrics-native-telemetry-engine",
    alias_route="/api/v2/r40/dora-telemetry",
    domain_dir="ai/dora_telemetry",
)
