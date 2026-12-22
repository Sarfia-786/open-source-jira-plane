"""Schema and strict validation for R40-F23 embedded BI dashboards."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F23"
SCHEMA_VERSION = "contracts.bi.embed.jwt.v1"
EVENT_TYPE = "com.kestrel.r40.r37_embedded_analytics_executive_dashboards.v1"
ENTITY_TABLE = "open_source_jira_plane_report_schedules_f23"

MIN_TTL_SECONDS = 30
MAX_TTL_SECONDS = 3600
DEFAULT_TTL_SECONDS = 300
DEFAULT_SCHEDULE_CRON = "0 9 * * 1"


@dataclass(frozen=True)
class WidgetMetric:
    """Validated widget metric entry for executive KPI rollup."""

    widget_id: str
    metric: str
    value: float


@dataclass(frozen=True)
class BiEmbedRequest:
    """Validated request payload for R40-F23 BI embed execution."""

    dashboard_id: str
    viewer_id: str
    ttl_seconds: int
    widgets: tuple[WidgetMetric, ...]
    schedule_cron: str


def validate_identifier(value: Any, field_name: str) -> str:
    """Validate that a required identifier field is a non-empty string."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must be a non-empty string")
    return cleaned


def _validate_widget(item: Any, index: int) -> WidgetMetric:
    """Validate a single widget metric dictionary."""
    if not isinstance(item, dict):
        raise ValueError(f"widgets[{index}] must be a dict")
    widget_id = validate_identifier(
        item.get("widget_id"),
        f"widgets[{index}].widget_id",
    )
    metric = validate_identifier(
        item.get("metric"),
        f"widgets[{index}].metric",
    )
    raw_value = item.get("value")
    if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
        raise ValueError(f"widgets[{index}].value must be a number")
    numeric = float(raw_value)
    if not math.isfinite(numeric):
        raise ValueError(f"widgets[{index}].value must be finite")
    return WidgetMetric(widget_id=widget_id, metric=metric, value=numeric)


def validate_bi_embed_payload(payload: dict[str, Any]) -> BiEmbedRequest:
    """Validate and normalize the R40-F23 input payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    dashboard_id = validate_identifier(
        payload.get("dashboard_id"),
        "dashboard_id",
    )
    viewer_id = validate_identifier(payload.get("viewer_id"), "viewer_id")

    raw_ttl = payload.get("ttl_seconds", DEFAULT_TTL_SECONDS)
    if isinstance(raw_ttl, bool) or not isinstance(raw_ttl, int):
        raise ValueError("ttl_seconds must be an integer")
    if raw_ttl < MIN_TTL_SECONDS or raw_ttl > MAX_TTL_SECONDS:
        raise ValueError(
            f"ttl_seconds must be between {MIN_TTL_SECONDS} "
            f"and {MAX_TTL_SECONDS}"
        )

    raw_widgets = payload.get("widgets")
    if not isinstance(raw_widgets, list) or not raw_widgets:
        raise ValueError("widgets must be a non-empty list")
    widgets = tuple(
        _validate_widget(item, idx) for idx, item in enumerate(raw_widgets)
    )

    raw_cron = payload.get("schedule_cron", DEFAULT_SCHEDULE_CRON)
    if raw_cron is None:
        schedule_cron = DEFAULT_SCHEDULE_CRON
    else:
        schedule_cron = validate_identifier(raw_cron, "schedule_cron")

    return BiEmbedRequest(
        dashboard_id=dashboard_id,
        viewer_id=viewer_id,
        ttl_seconds=raw_ttl,
        widgets=widgets,
        schedule_cron=schedule_cron,
    )
