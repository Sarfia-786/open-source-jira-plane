"""Isolated feature manifest for R40-F20 (stripe-usage-metering-self-serve-billing)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F20",
    issue_number=87,
    batch_number=4,
    slug="stripe-usage-metering-self-serve-billing",
    db_table="open_source_jira_plane_billing_entitlements_f20",
    canonical_route="/api/v2/open_source_jira_plane/stripe-usage-metering-self-serve-billing",
    alias_route="/api/v2/r40/billing-metering",
    domain_dir="billing/metering",
)
