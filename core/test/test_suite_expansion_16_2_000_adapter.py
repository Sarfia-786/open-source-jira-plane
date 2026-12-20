"""R40-F01 Test Suite Expansion adapter (OTel ring buffer + feature flags)."""

from __future__ import annotations

import collections
import threading
from typing import Any, Optional


class OTelSpanRingBuffer:
    """Thread-safe bounded 1000-event non-blocking telemetry ring buffer."""

    def __init__(self, capacity: int = 1000) -> None:
        self.capacity = max(1, int(capacity))
        self._lock = threading.Lock()
        self._events: collections.deque[dict[str, Any]] = collections.deque(
            maxlen=self.capacity
        )

    def emit(self, name: str, attributes: dict[str, Any]) -> None:
        with self._lock:
            self._events.append({"name": name, "attributes": dict(attributes)})

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)

    def __len__(self) -> int:
        with self._lock:
            return len(self._events)


class StaticFeatureFlagAdapter:
    """Static local default feature flag evaluator ([SES-3])."""

    DEFAULTS = {
        "r40_f01_enabled": True,
        "r40_f01_sse_enabled": True,
        "r40_f01_strict_rbac": True,
    }

    def __init__(self, overrides: Optional[dict[str, bool]] = None) -> None:
        self._flags = dict(self.DEFAULTS)
        if overrides:
            self._flags.update(overrides)

    def is_enabled(self, flag_name: str) -> bool:
        return bool(self._flags.get(flag_name, False))
