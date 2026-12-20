"""Schema and validation for R40-F11 telemetry & usage metering hook."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F11"
SCHEMA_VERSION = "contracts.telemetry.otel.v1"
EVENT_TYPE = "com.kestrel.r40.r07_telemetry_error_usage_metering_hook.v1"

ALLOWED_SPAN_STATUSES = frozenset({"ok", "error"})
MAX_SERVICE_NAME_LENGTH = 128


@dataclass(frozen=True)
class TelemetrySpan:
    """Validated telemetry span record."""

    span_id: str
    trace_id: str
    operation: str
    duration_ms: float
    status: str
    cost_usd: float = 0.0
    usage_units: float = 0.0
    tenant_id: str | None = None

    def to_dict(self, *, sample_reason: str) -> dict[str, Any]:
        """Serialize span for metered output."""
        data: dict[str, Any] = {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "operation": self.operation,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "cost_usd": self.cost_usd,
            "usage_units": self.usage_units,
            "sample_reason": sample_reason,
        }
        if self.tenant_id is not None:
            data["tenant_id"] = self.tenant_id
        return data


@dataclass(frozen=True)
class TelemetryMeteringRequest:
    """Validated R40-F11 metering request envelope."""

    schema_version: str
    service_name: str
    slo_target_pct: float
    latency_threshold_ms: float
    cost_anomaly_usd: float
    head_sample_rate: float
    spans: tuple[TelemetrySpan, ...]


def _require_non_empty_str(
    value: Any, field_name: str, *, max_len: int | None = None
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field_name}' must be a non-empty string.")
    cleaned = value.strip()
    if max_len is not None and len(cleaned) > max_len:
        raise ValueError(
            f"'{field_name}' must be at most {max_len} characters."
        )
    return cleaned


def _require_number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"'{field_name}' must be a numeric value.")
    return float(value)


def _parse_span(raw: Any, index: int) -> TelemetrySpan:
    if not isinstance(raw, dict):
        raise ValueError(f"spans[{index}] must be a dictionary.")

    span_id = _require_non_empty_str(
        raw.get("span_id"), f"spans[{index}].span_id"
    )
    trace_id = _require_non_empty_str(
        raw.get("trace_id"), f"spans[{index}].trace_id"
    )
    operation = _require_non_empty_str(
        raw.get("operation"), f"spans[{index}].operation"
    )
    duration_ms = _require_number(
        raw.get("duration_ms"), f"spans[{index}].duration_ms"
    )
    if duration_ms < 0.0:
        raise ValueError(f"spans[{index}].duration_ms must be >= 0.")

    status = raw.get("status")
    if status not in ALLOWED_SPAN_STATUSES:
        raise ValueError(f"spans[{index}].status must be 'ok' or 'error'.")

    cost_usd = 0.0
    if "cost_usd" in raw and raw["cost_usd"] is not None:
        cost_usd = _require_number(raw["cost_usd"], f"spans[{index}].cost_usd")
        if cost_usd < 0.0:
            raise ValueError(f"spans[{index}].cost_usd must be >= 0.")

    usage_units = 0.0
    if "usage_units" in raw and raw["usage_units"] is not None:
        usage_units = _require_number(
            raw["usage_units"], f"spans[{index}].usage_units"
        )
        if usage_units < 0.0:
            raise ValueError(f"spans[{index}].usage_units must be >= 0.")

    span_tenant_id: str | None = None
    if "tenant_id" in raw and raw["tenant_id"] is not None:
        span_tenant_id = _require_non_empty_str(
            raw["tenant_id"], f"spans[{index}].tenant_id"
        )

    return TelemetrySpan(
        span_id=span_id,
        trace_id=trace_id,
        operation=operation,
        duration_ms=duration_ms,
        status=status,
        cost_usd=cost_usd,
        usage_units=usage_units,
        tenant_id=span_tenant_id,
    )


def validate_telemetry_payload(
    payload: dict[str, Any],
) -> TelemetryMeteringRequest:
    """Validate and normalize an R40-F11 telemetry metering payload."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dictionary.")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version: expected '{SCHEMA_VERSION}'."
        )

    service_name = _require_non_empty_str(
        payload.get("service_name"),
        "service_name",
        max_len=MAX_SERVICE_NAME_LENGTH,
    )

    slo_target_pct = _require_number(
        payload.get("slo_target_pct", 99.9), "slo_target_pct"
    )
    if not (0.0 < slo_target_pct <= 100.0):
        raise ValueError("slo_target_pct must be in (0.0, 100.0].")

    latency_threshold_ms = _require_number(
        payload.get("latency_threshold_ms", 250.0), "latency_threshold_ms"
    )
    if latency_threshold_ms <= 0.0:
        raise ValueError("latency_threshold_ms must be > 0.")

    cost_anomaly_usd = _require_number(
        payload.get("cost_anomaly_usd", 1.0), "cost_anomaly_usd"
    )
    if cost_anomaly_usd <= 0.0:
        raise ValueError("cost_anomaly_usd must be > 0.")

    head_sample_rate = _require_number(
        payload.get("head_sample_rate", 0.1), "head_sample_rate"
    )
    if not (0.0 <= head_sample_rate <= 1.0):
        raise ValueError("head_sample_rate must be in [0.0, 1.0].")

    raw_spans = payload.get("spans")
    if not isinstance(raw_spans, list) or len(raw_spans) == 0:
        raise ValueError("'spans' must be a non-empty list of span dicts.")

    parsed_spans = tuple(
        _parse_span(span, idx) for idx, span in enumerate(raw_spans)
    )

    return TelemetryMeteringRequest(
        schema_version=schema_version,
        service_name=service_name,
        slo_target_pct=slo_target_pct,
        latency_threshold_ms=latency_threshold_ms,
        cost_anomaly_usd=cost_anomaly_usd,
        head_sample_rate=head_sample_rate,
        spans=parsed_spans,
    )
