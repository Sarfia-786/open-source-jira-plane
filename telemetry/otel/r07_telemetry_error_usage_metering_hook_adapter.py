"""Adapter for R40-F11 adaptive sampling and SES-2 ring-buffer fallback."""

from __future__ import annotations

import collections
import hashlib
import threading
from dataclasses import dataclass
from typing import Any

from telemetry.otel.r07_telemetry_error_usage_metering_hook_schema import (
    TelemetryMeteringRequest,
    TelemetrySpan,
)

DEGRADED_FALLBACK_REASON = "ses2_otel_collector_degraded"
RING_BUFFER_CAPACITY = 4096


@dataclass(frozen=True)
class SamplingOutcome:
    """Result of tenant filtering and adaptive head/tail sampling."""

    valid_spans: tuple[TelemetrySpan, ...]
    sampled_spans: list[dict[str, Any]]
    dropped_spans_count: int
    dropped_cross_tenant_count: int
    degraded_fallback_used: bool
    fallback_reason: str | None


class LocalTelemetryRingBuffer:
    """Thread-safe per-tenant local ring buffer for SES-2 degraded mode."""

    def __init__(self, *, capacity: int = RING_BUFFER_CAPACITY) -> None:
        self._capacity = capacity
        self._lock = threading.Lock()
        self._buffers: dict[str, collections.deque[dict[str, Any]]] = {}

    def record(self, tenant_id: str, span_record: dict[str, Any]) -> int:
        """Append a span record to the tenant's bounded ring buffer."""
        with self._lock:
            buf = self._buffers.get(tenant_id)
            if buf is None:
                buf = collections.deque(maxlen=self._capacity)
                self._buffers[tenant_id] = buf
            buf.append(dict(span_record))
            return len(buf)

    def snapshot(self, tenant_id: str) -> list[dict[str, Any]]:
        """Return a shallow copy of buffered spans for a tenant."""
        with self._lock:
            buf = self._buffers.get(tenant_id)
            return list(buf) if buf is not None else []

    def clear(self, tenant_id: str | None = None) -> None:
        """Clear ring buffer for a tenant or all tenants."""
        with self._lock:
            if tenant_id is None:
                self._buffers.clear()
            else:
                self._buffers.pop(tenant_id, None)


_LOCAL_RING_BUFFER = LocalTelemetryRingBuffer()


def get_local_ring_buffer() -> LocalTelemetryRingBuffer:
    """Return the shared per-tenant local ring buffer instance."""
    return _LOCAL_RING_BUFFER


def should_head_sample(trace_id: str, head_sample_rate: float) -> bool:
    """Deterministic SHA-256 head-sampling decision for normal spans."""
    if head_sample_rate <= 0.0:
        return False
    if head_sample_rate >= 1.0:
        return True
    digest_hex = hashlib.sha256(trace_id.encode("utf-8")).hexdigest()
    bucket = int(digest_hex[:8], 16) / 0xFFFFFFFF
    return bucket <= head_sample_rate


def _classify_tail_priority(
    span: TelemetrySpan,
    *,
    latency_threshold_ms: float,
    cost_anomaly_usd: float,
) -> str | None:
    if span.status == "error":
        return "error"
    if span.duration_ms >= latency_threshold_ms:
        return "high_latency"
    if span.cost_usd >= cost_anomaly_usd:
        return "cost_anomaly"
    return None


def sample_and_dispatch_spans(
    *,
    tenant_id: str,
    request: TelemetryMeteringRequest,
    degraded_mode: bool = False,
) -> SamplingOutcome:
    """Filter cross-tenant spans, apply adaptive sampling, handle SES-2."""
    valid_spans: list[TelemetrySpan] = []
    sampled_spans: list[dict[str, Any]] = []
    dropped_spans_count = 0
    dropped_cross_tenant_count = 0

    for span in request.spans:
        if span.tenant_id is not None and span.tenant_id != tenant_id:
            dropped_cross_tenant_count += 1
            continue

        valid_spans.append(span)
        tail_reason = _classify_tail_priority(
            span,
            latency_threshold_ms=request.latency_threshold_ms,
            cost_anomaly_usd=request.cost_anomaly_usd,
        )

        if degraded_mode:
            if span.status == "error":
                record = span.to_dict(sample_reason="degraded_error_preserved")
                _LOCAL_RING_BUFFER.record(tenant_id, record)
                sampled_spans.append(record)
            elif tail_reason is not None:
                record = span.to_dict(sample_reason=f"degraded_{tail_reason}")
                _LOCAL_RING_BUFFER.record(tenant_id, record)
                sampled_spans.append(record)
            else:
                dropped_spans_count += 1
            continue

        if tail_reason is not None:
            sampled_spans.append(span.to_dict(sample_reason=tail_reason))
        elif should_head_sample(span.trace_id, request.head_sample_rate):
            sampled_spans.append(span.to_dict(sample_reason="head_sampled"))
        else:
            dropped_spans_count += 1

    return SamplingOutcome(
        valid_spans=tuple(valid_spans),
        sampled_spans=sampled_spans,
        dropped_spans_count=dropped_spans_count,
        dropped_cross_tenant_count=dropped_cross_tenant_count,
        degraded_fallback_used=degraded_mode,
        fallback_reason=(DEGRADED_FALLBACK_REASON if degraded_mode else None),
    )
