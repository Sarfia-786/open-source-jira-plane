"""Schema and strict validation for R26 ARR-Weighted Roadmap Intake."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = "internal.core.v1"
FEATURE_ID = "R40-F07"
EVENT_TYPE = "com.kestrel.r40.r26_arr_weighted_roadmap_intake.v1"

_TARGET_SLUG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")
_URL_PREFIXES = (
    "http:",
    "https:",
    "ftp:",
    "file:",
    "javascript:",
    "data:",
)


class ARRIntakeValidationError(ValueError):
    """Raised when an ARR-weighted roadmap intake payload is invalid."""


@dataclass(frozen=True)
class ARRIntakeItem:
    """Validated roadmap intake item with ARR and priority attributes."""

    item_id: str
    title: str
    arr_usd: float
    urgency: float
    effort: float
    target: str
    target_url: str | None = None
    segment: str = "standard"
    account_count: int = 1
    account_id: str | None = None


@dataclass(frozen=True)
class ARRIntakeRequest:
    """Validated ARR-weighted roadmap intake request."""

    schema_version: str
    intake_id: str
    items: tuple[ARRIntakeItem, ...]
    target_url: str | None = None
    max_retries: int = 3
    base_delay_ms: int = 250


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ARRIntakeValidationError(
            f"{field_name} must be a non-empty string"
        )
    return value.strip()


def _require_finite_number(
    value: Any,
    field_name: str,
    *,
    allow_zero: bool,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ARRIntakeValidationError(f"{field_name} must be a finite number")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ARRIntakeValidationError(f"{field_name} must be a finite number")
    if allow_zero:
        if numeric < 0.0:
            raise ARRIntakeValidationError(f"{field_name} must be >= 0")
    else:
        if numeric <= 0.0:
            raise ARRIntakeValidationError(f"{field_name} must be > 0")
    return numeric


def _validate_target_url(value: Any, field_name: str) -> str:
    url = _require_non_empty_str(value, field_name)
    if any(ch.isspace() for ch in url):
        raise ARRIntakeValidationError(
            f"{field_name} must not contain whitespace"
        )
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise ARRIntakeValidationError(
            f"{field_name} must use the https scheme"
        )
    if not parsed.netloc or not parsed.hostname:
        raise ARRIntakeValidationError(
            f"{field_name} must include a valid hostname"
        )
    if parsed.username is not None or parsed.password is not None:
        raise ARRIntakeValidationError(
            f"{field_name} must not contain embedded credentials"
        )
    return url


def _validate_target(value: Any, field_name: str) -> str:
    raw = _require_non_empty_str(value, field_name)
    lowered = raw.lower()
    if "://" in raw or lowered.startswith(_URL_PREFIXES):
        return _validate_target_url(raw, field_name)
    if not _TARGET_SLUG_RE.match(raw):
        raise ARRIntakeValidationError(
            f"{field_name} must be a valid target identifier or https URL"
        )
    return raw


def _validate_item(raw_item: Any, index: int) -> ARRIntakeItem:
    if not isinstance(raw_item, dict):
        raise ARRIntakeValidationError(f"items[{index}] must be a mapping")

    item_id = _require_non_empty_str(
        raw_item.get("item_id"), f"items[{index}].item_id"
    )
    title = _require_non_empty_str(
        raw_item.get("title"), f"items[{index}].title"
    )
    arr_usd = _require_finite_number(
        raw_item.get("arr_usd"),
        f"items[{index}].arr_usd",
        allow_zero=True,
    )
    urgency_raw = raw_item.get("urgency", 1.0)
    urgency = _require_finite_number(
        urgency_raw,
        f"items[{index}].urgency",
        allow_zero=False,
    )
    effort_raw = raw_item.get("effort", 1.0)
    effort = _require_finite_number(
        effort_raw,
        f"items[{index}].effort",
        allow_zero=False,
    )
    target = _validate_target(
        raw_item.get("target", "linear"), f"items[{index}].target"
    )

    raw_target_url = raw_item.get("target_url")
    target_url: str | None = None
    if raw_target_url is not None:
        target_url = _validate_target_url(
            raw_target_url, f"items[{index}].target_url"
        )

    raw_segment = raw_item.get("segment", "standard")
    segment = _require_non_empty_str(
        raw_segment, f"items[{index}].segment"
    ).lower()

    raw_accounts = raw_item.get("account_count", 1)
    if (
        isinstance(raw_accounts, bool)
        or not isinstance(raw_accounts, int)
        or raw_accounts < 1
    ):
        raise ARRIntakeValidationError(
            f"items[{index}].account_count must be an integer >= 1"
        )

    raw_account_id = raw_item.get("account_id")
    account_id: str | None = None
    if raw_account_id is not None:
        account_id = _require_non_empty_str(
            raw_account_id, f"items[{index}].account_id"
        )

    return ARRIntakeItem(
        item_id=item_id,
        title=title,
        arr_usd=arr_usd,
        urgency=urgency,
        effort=effort,
        target=target,
        target_url=target_url,
        segment=segment,
        account_count=raw_accounts,
        account_id=account_id,
    )


def validate_arr_intake_payload(payload: dict[str, Any]) -> ARRIntakeRequest:
    """Validate and normalize an ARR-weighted roadmap intake payload."""
    if not isinstance(payload, dict):
        raise ARRIntakeValidationError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ARRIntakeValidationError(
            f"unsupported schema_version: {schema_version!r}"
        )

    intake_id = _require_non_empty_str(payload.get("intake_id"), "intake_id")

    raw_items = payload.get("items")
    if not isinstance(raw_items, list) or len(raw_items) == 0:
        raise ARRIntakeValidationError("items must be a non-empty list")

    validated_items = tuple(
        _validate_item(item, idx) for idx, item in enumerate(raw_items)
    )

    raw_target_url = payload.get("target_url")
    target_url: str | None = None
    if raw_target_url is not None:
        target_url = _validate_target_url(raw_target_url, "target_url")

    max_retries = payload.get("max_retries", 3)
    if (
        isinstance(max_retries, bool)
        or not isinstance(max_retries, int)
        or max_retries < 0
        or max_retries > 10
    ):
        raise ARRIntakeValidationError(
            "max_retries must be an integer between 0 and 10"
        )

    base_delay_ms = payload.get("base_delay_ms", 250)
    if (
        isinstance(base_delay_ms, bool)
        or not isinstance(base_delay_ms, int)
        or base_delay_ms <= 0
    ):
        raise ARRIntakeValidationError(
            "base_delay_ms must be a positive integer"
        )

    return ARRIntakeRequest(
        schema_version=schema_version,
        intake_id=intake_id,
        items=validated_items,
        target_url=target_url,
        max_retries=max_retries,
        base_delay_ms=base_delay_ms,
    )
