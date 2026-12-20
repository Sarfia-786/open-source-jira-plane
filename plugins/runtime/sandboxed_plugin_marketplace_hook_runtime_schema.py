"""Schema and validation for R40-F32 sandboxed plugin hook runtime."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F32"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.sandboxed_plugin_marketplace_hook_runtime.v1"
SLA_COLD_START_MS = 20.0
_MIN_MEMORY_MB = 16
_MAX_MEMORY_MB = 512
_MIN_TIMEOUT_MS = 10
_MAX_TIMEOUT_MS = 5000


@dataclass(frozen=True)
class PluginHookRequest:
    """Validated request payload for R40-F32 sandboxed hook execution."""

    plugin_id: str
    hook_event: str
    requested_capabilities: tuple[str, ...]
    granted_capabilities: tuple[str, ...]
    memory_limit_mb: int = 64
    timeout_ms: int = 500
    measured_cold_start_ms: float = 9.5


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_str_list(value: Any, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings")
    items: list[str] = []
    for idx, entry in enumerate(value):
        items.append(_require_non_empty_str(entry, f"{field_name}[{idx}]"))
    return tuple(items)


def _require_int_range(
    value: Any, field_name: str, minimum: int, maximum: int
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(f"{field_name} must be between {minimum}..{maximum}")
    return value


def validate_plugin_payload(payload: dict[str, Any]) -> PluginHookRequest:
    """Validate and normalize an R40-F32 input payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    plugin_id = _require_non_empty_str(payload.get("plugin_id"), "plugin_id")
    hook_event = _require_non_empty_str(
        payload.get("hook_event"), "hook_event"
    )
    requested = _require_str_list(
        payload.get("requested_capabilities"), "requested_capabilities"
    )
    granted = _require_str_list(
        payload.get("granted_capabilities"), "granted_capabilities"
    )
    memory_limit_mb = _require_int_range(
        payload.get("memory_limit_mb", 64),
        "memory_limit_mb",
        _MIN_MEMORY_MB,
        _MAX_MEMORY_MB,
    )
    timeout_ms = _require_int_range(
        payload.get("timeout_ms", 500),
        "timeout_ms",
        _MIN_TIMEOUT_MS,
        _MAX_TIMEOUT_MS,
    )

    raw_cold_start = payload.get("measured_cold_start_ms", 9.5)
    if isinstance(raw_cold_start, bool) or not isinstance(
        raw_cold_start, (int, float)
    ):
        raise ValueError("measured_cold_start_ms must be a number >= 0")
    measured_cold_start = float(raw_cold_start)
    if measured_cold_start < 0:
        raise ValueError("measured_cold_start_ms must be >= 0")

    return PluginHookRequest(
        plugin_id=plugin_id,
        hook_event=hook_event,
        requested_capabilities=requested,
        granted_capabilities=granted,
        memory_limit_mb=memory_limit_mb,
        timeout_ms=timeout_ms,
        measured_cold_start_ms=measured_cold_start,
    )
