"""Schema and validation for R40-F20 Stripe usage metering and billing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F20"
SCHEMA_VERSION = "contracts.telemetry.otel.v1"
EVENT_TYPE = "com.kestrel.r40.stripe_usage_metering_self_serve_billing.v1"
ENTITY_TABLE = "open_source_jira_plane_billing_entitlements_f20"

ALLOWED_PLAN_TIERS: frozenset[str] = frozenset(
    {"free", "pro", "team", "enterprise"}
)
ALLOWED_METRICS: frozenset[str] = frozenset(
    {"seats", "api_calls", "storage_gb", "ai_tokens"}
)
BILLING_PERIOD_PATTERN = re.compile(r"^\d{4}-\d{2}$")

PLAN_QUOTAS: dict[str, dict[str, int | None]] = {
    "free": {
        "seats": 5,
        "api_calls": 10_000,
        "storage_gb": 5,
        "ai_tokens": 50_000,
    },
    "pro": {
        "seats": 25,
        "api_calls": 250_000,
        "storage_gb": 100,
        "ai_tokens": 1_000_000,
    },
    "team": {
        "seats": 100,
        "api_calls": 2_000_000,
        "storage_gb": 500,
        "ai_tokens": 10_000_000,
    },
    "enterprise": {
        "seats": None,
        "api_calls": None,
        "storage_gb": None,
        "ai_tokens": None,
    },
}

PLAN_BASE_PRICE_CENTS: dict[str, int] = {
    "free": 0,
    "pro": 2900,
    "team": 9900,
    "enterprise": 49900,
}

DEFAULT_UNIT_PRICE_CENTS: dict[str, int] = {
    "seats": 1500,
    "api_calls": 1,
    "storage_gb": 25,
    "ai_tokens": 1,
}

DEFAULT_OVERAGE_PRICE_CENTS: dict[str, int] = {
    "seats": 2000,
    "api_calls": 2,
    "storage_gb": 40,
    "ai_tokens": 2,
}


@dataclass(frozen=True)
class UsageEvent:
    """Validated usage event entry for a billing window."""

    metric: str
    quantity: int
    unit_price_cents: int


@dataclass(frozen=True)
class ValidatedBillingPayload:
    """Validated R40-F20 request payload."""

    plan_tier: str
    billing_period: str
    usage_events: tuple[UsageEvent, ...]
    stripe_signature: str | None


def _require_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < 0:
        raise ValueError(f"{field_name} must be >= 0")
    return value


def validate_billing_payload(
    payload: dict[str, Any],
) -> ValidatedBillingPayload:
    """Strictly validate an R40-F20 billing metering payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    raw_tier = payload.get("plan_tier", "pro")
    if not isinstance(raw_tier, str) or raw_tier not in ALLOWED_PLAN_TIERS:
        allowed = ", ".join(sorted(ALLOWED_PLAN_TIERS))
        raise ValueError(f"plan_tier must be one of: {allowed}")

    raw_period = payload.get("billing_period", "2026-12")
    if not isinstance(raw_period, str) or not BILLING_PERIOD_PATTERN.match(
        raw_period
    ):
        raise ValueError("billing_period must match ^\\d{4}-\\d{2}$")

    raw_events = payload.get("usage_events")
    if not isinstance(raw_events, list) or len(raw_events) == 0:
        raise ValueError("usage_events must be a non-empty list")

    validated_events: list[UsageEvent] = []
    for idx, item in enumerate(raw_events):
        if not isinstance(item, dict):
            raise ValueError(f"usage_events[{idx}] must be a dict")

        metric = item.get("metric")
        if not isinstance(metric, str) or metric not in ALLOWED_METRICS:
            allowed_m = ", ".join(sorted(ALLOWED_METRICS))
            raise ValueError(
                f"usage_events[{idx}].metric must be one of: {allowed_m}"
            )

        quantity = _require_non_negative_int(
            item.get("quantity"), f"usage_events[{idx}].quantity"
        )

        if "unit_price_cents" in item and item["unit_price_cents"] is not None:
            unit_price_cents = _require_non_negative_int(
                item["unit_price_cents"],
                f"usage_events[{idx}].unit_price_cents",
            )
        else:
            unit_price_cents = DEFAULT_UNIT_PRICE_CENTS[metric]

        validated_events.append(
            UsageEvent(
                metric=metric,
                quantity=quantity,
                unit_price_cents=unit_price_cents,
            )
        )

    raw_sig = payload.get("stripe_signature")
    if raw_sig is not None and not isinstance(raw_sig, str):
        raise ValueError("stripe_signature must be a string if provided")

    return ValidatedBillingPayload(
        plan_tier=raw_tier,
        billing_period=raw_period,
        usage_events=tuple(validated_events),
        stripe_signature=raw_sig,
    )
