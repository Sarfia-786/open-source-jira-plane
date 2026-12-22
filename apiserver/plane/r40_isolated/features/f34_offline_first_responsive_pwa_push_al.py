"""Isolated feature manifest for R40-F34 (offline-first-responsive-pwa-push-alerts)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F34",
    issue_number=87,
    batch_number=7,
    slug="offline-first-responsive-pwa-push-alerts",
    db_table="open_source_jira_plane_mobile_sync_cursors_f34",
    canonical_route="/api/v2/open_source_jira_plane/offline-first-responsive-pwa-push-alerts",
    alias_route="/api/v2/r40/mobile-pwa",
    domain_dir="mobile/pwa",
)
