"""Schema validation for R40-F37 cross-org federated sharing."""

from __future__ import annotations

import math
from typing import Any

FEATURE_ID = "R40-F37"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.cross_org_federated_sharing_data_marketplace.v1"
SLA_NEGOTIATION_MS = 50.0
DEFAULT_HANDSHAKE_TTL_SECONDS = 300
MIN_HANDSHAKE_TTL_SECONDS = 30
MAX_HANDSHAKE_TTL_SECONDS = 86400
SUPPORTED_CAPABILITIES = frozenset(
    {
        "aggregate",
        "delta-sync",
        "lineage",
        "query",
        "read",
        "stream",
        "zk-proof",
    }
)
VALID_DATA_CLASSIFICATIONS = frozenset(
    {
        "public",
        "internal",
        "confidential",
        "restricted",
    }
)
ALLOWED_REBAC_PREFIXES = (
    "dataset:",
    "federation:",
    "marketplace:",
    "org:",
    "tenant:",
)


def _validate_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_unique_str_list(
    raw_items: Any,
    field_name: str,
    *,
    lowercase: bool = False,
) -> list[str]:
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError(f"{field_name} must be a non-empty list")
    items: list[str] = []
    seen: set[str] = set()
    for index, raw_item in enumerate(raw_items):
        if not isinstance(raw_item, str) or not raw_item.strip():
            raise ValueError(
                f"{field_name}[{index}] must be a non-empty string"
            )
        normalized = raw_item.strip()
        if lowercase:
            normalized = normalized.lower()
        if normalized in seen:
            raise ValueError(f"Duplicate entry '{normalized}' in {field_name}")
        seen.add(normalized)
        items.append(normalized)
    return items


def _validate_int_range(
    value: Any,
    field_name: str,
    minimum: int,
    maximum: int,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(
            f"{field_name} must be between {minimum} and {maximum}"
        )
    return value


def validate_federation_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an R40-F37 federated sharing payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version", SCHEMA_VERSION)
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    partner_org_id = _validate_non_empty_str(
        payload.get("partner_org_id"),
        "partner_org_id",
    )

    requested_capabilities = _validate_unique_str_list(
        payload.get("requested_capabilities"),
        "requested_capabilities",
        lowercase=True,
    )

    data_classification = _validate_non_empty_str(
        payload.get("data_classification"),
        "data_classification",
    ).lower()
    if data_classification not in VALID_DATA_CLASSIFICATIONS:
        allowed = ", ".join(sorted(VALID_DATA_CLASSIFICATIONS))
        raise ValueError(f"data_classification must be one of: {allowed}")

    rebac_scopes = _validate_unique_str_list(
        payload.get("rebac_scopes"),
        "rebac_scopes",
    )

    handshake_ttl_seconds = _validate_int_range(
        payload.get("handshake_ttl_seconds", DEFAULT_HANDSHAKE_TTL_SECONDS),
        "handshake_ttl_seconds",
        MIN_HANDSHAKE_TTL_SECONDS,
        MAX_HANDSHAKE_TTL_SECONDS,
    )

    expected_hmac: str | None = None
    raw_expected_hmac = payload.get("expected_hmac")
    if raw_expected_hmac is not None:
        expected_hmac = _validate_non_empty_str(
            raw_expected_hmac,
            "expected_hmac",
        )

    measured_negotiation_ms: float | None = None
    raw_latency = payload.get("measured_negotiation_ms")
    if raw_latency is not None:
        if isinstance(raw_latency, bool) or not isinstance(
            raw_latency, (int, float)
        ):
            raise ValueError(
                "measured_negotiation_ms must be a non-negative number"
            )
        numeric_latency = float(raw_latency)
        if not math.isfinite(numeric_latency) or numeric_latency < 0.0:
            raise ValueError(
                "measured_negotiation_ms must be a non-negative number"
            )
        measured_negotiation_ms = numeric_latency

    return {
        "schema_version": SCHEMA_VERSION,
        "partner_org_id": partner_org_id,
        "requested_capabilities": requested_capabilities,
        "data_classification": data_classification,
        "rebac_scopes": rebac_scopes,
        "handshake_ttl_seconds": handshake_ttl_seconds,
        "expected_hmac": expected_hmac,
        "measured_negotiation_ms": measured_negotiation_ms,
    }


__all__ = [
    "ALLOWED_REBAC_PREFIXES",
    "DEFAULT_HANDSHAKE_TTL_SECONDS",
    "EVENT_TYPE",
    "FEATURE_ID",
    "MAX_HANDSHAKE_TTL_SECONDS",
    "MIN_HANDSHAKE_TTL_SECONDS",
    "SCHEMA_VERSION",
    "SLA_NEGOTIATION_MS",
    "SUPPORTED_CAPABILITIES",
    "VALID_DATA_CLASSIFICATIONS",
    "validate_federation_payload",
]
