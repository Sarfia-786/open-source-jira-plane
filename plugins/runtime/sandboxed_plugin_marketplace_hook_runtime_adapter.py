"""Adapter layer for R40-F32 sandboxed plugin marketplace hook runtime."""

from __future__ import annotations

from typing import Any

from .sandboxed_plugin_marketplace_hook_runtime_service import (
    SandboxedPluginRuntimeService,
)


class SandboxedPluginRuntimeAdapter:
    """Adapter exposing the R40-F32 runtime service behind execute()."""

    def __init__(
        self, service: SandboxedPluginRuntimeService | None = None
    ) -> None:
        self._service = service or SandboxedPluginRuntimeService()

    def execute(
        self, tenant_id: str, actor_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Execute R40-F32 sandboxed hook runtime and return result dict."""
        return self._service.process(tenant_id, actor_id, payload)


def execute_r40_f32(
    tenant_id: str, actor_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Module-level convenience entrypoint for R40-F32."""
    return SandboxedPluginRuntimeAdapter().execute(
        tenant_id, actor_id, payload
    )
