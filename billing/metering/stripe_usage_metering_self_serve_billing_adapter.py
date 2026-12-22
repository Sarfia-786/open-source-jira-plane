"""Adapter helpers for R40-F20 Stripe HMAC verification and metering math."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any

from billing.metering.stripe_usage_metering_self_serve_billing_schema import (
    DEFAULT_OVERAGE_PRICE_CENTS,
    PLAN_BASE_PRICE_CENTS,
    PLAN_QUOTAS,
    UsageEvent,
)

DEFAULT_STRIPE_SECRET_ENV = "PLANE_STRIPE_WEBHOOK_SECRET"
DEFAULT_STRIPE_DEV_SECRET = "plane-r40-f20-dev-stripe-secret"


def canonical_json(data: dict[str, Any]) -> str:
    """Serialize a dict deterministically for hashing and HMAC checks."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def compute_payload_hash(data: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest of a canonical JSON payload."""
    encoded = canonical_json(data).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_stripe_signature(
    payload_body: str,
    stripe_signature: str | None,
) -> bool:
    """Verify an HMAC-SHA256 Stripe webhook signature without raising."""
    if not stripe_signature:
        return False
    secret = os.environ.get(
        DEFAULT_STRIPE_SECRET_ENV, DEFAULT_STRIPE_DEV_SECRET
    )
    expected = hmac.new(
        secret.encode("utf-8"),
        payload_body.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, stripe_signature.strip())


def aggregate_usage_events(
    events: tuple[UsageEvent, ...],
) -> tuple[dict[str, int], dict[str, int]]:
    """Aggregate usage quantities and weighted unit costs by metric."""
    aggregated_usage: dict[str, int] = {}
    usage_subtotal_by_metric: dict[str, int] = {}
    for event in events:
        aggregated_usage[event.metric] = (
            aggregated_usage.get(event.metric, 0) + event.quantity
        )
        usage_subtotal_by_metric[event.metric] = usage_subtotal_by_metric.get(
            event.metric, 0
        ) + (event.quantity * event.unit_price_cents)
    return aggregated_usage, usage_subtotal_by_metric


def evaluate_entitlements(
    aggregated_usage: dict[str, int],
    plan_tier: str,
    *,
    degraded_mode: bool = False,
) -> dict[str, dict[str, Any]]:
    """Evaluate per-metric quota entitlements for the active plan tier."""
    quotas = PLAN_QUOTAS[plan_tier]
    entitlements: dict[str, dict[str, Any]] = {}
    for metric, used in sorted(aggregated_usage.items()):
        quota = quotas[metric]
        if quota is None:
            overage_units = 0
            within_quota = True
        else:
            overage_units = max(0, used - quota)
            within_quota = overage_units == 0
        entitlements[metric] = {
            "used": used,
            "quota": quota,
            "within_quota": within_quota,
            "overage_units": overage_units,
            "grace_window_applied": degraded_mode,
        }
    return entitlements


def compute_invoice_totals(
    plan_tier: str,
    usage_subtotal_by_metric: dict[str, int],
    entitlements: dict[str, dict[str, Any]],
) -> tuple[int, int, int]:
    """Compute integer-cent (subtotal_cents, overage_cents, total_cents)."""
    base_cents = PLAN_BASE_PRICE_CENTS[plan_tier]
    usage_cents = sum(usage_subtotal_by_metric.values())
    subtotal_cents = base_cents + usage_cents

    overage_cents = 0
    for metric, info in entitlements.items():
        overage_units = int(info["overage_units"])
        if overage_units > 0:
            overage_cents += (
                overage_units * DEFAULT_OVERAGE_PRICE_CENTS[metric]
            )

    total_cents = subtotal_cents + overage_cents
    return subtotal_cents, overage_cents, total_cents
