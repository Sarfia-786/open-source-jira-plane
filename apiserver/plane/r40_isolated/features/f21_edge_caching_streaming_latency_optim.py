"""Isolated feature manifest for R40-F21 (edge-caching-streaming-latency-optimization)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F21",
    issue_number=87,
    batch_number=5,
    slug="edge-caching-streaming-latency-optimization",
    db_table="open_source_jira_plane_perf_benchmark_runs_f21",
    canonical_route="/api/v2/open_source_jira_plane/edge-caching-streaming-latency-optimization",
    alias_route="/api/v2/r40/edge-perf",
    domain_dir="core/perf",
)
