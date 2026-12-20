"""Isolated feature manifest for R40-F11 (r07-telemetry-error-usage-metering-hook)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F11",
    issue_number=87,
    batch_number=3,
    slug="r07-telemetry-error-usage-metering-hook",
    db_table="open_source_jira_plane_telemetry_slo_windows_f11",
    canonical_route="/api/v2/open_source_jira_plane/r07-telemetry-error-usage-metering-hook",
    alias_route="/api/v2/r40/telemetry-otel",
    domain_dir="telemetry/otel",
)
