"""Adapter entrypoint for R40-F34 offline-first PWA and push alerts."""

from __future__ import annotations

from typing import Any

from mobile.pwa.offline_first_responsive_pwa_push_alerts_schema import (
    validate_pwa_payload,
)
from mobile.pwa.offline_first_responsive_pwa_push_alerts_service import (
    OfflineFirstPwaService,
)


def _validate_identifier(value: str, name: str) -> str:
    """Ensure tenant or actor identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class OfflineFirstPwaAdapter:
    """Adapter wiring schema validation and R40-F34 sync service."""

    def __init__(
        self,
        service: OfflineFirstPwaService | None = None,
    ) -> None:
        self._service = service or OfflineFirstPwaService()

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate payload and execute R40-F34 offline sync workflow."""
        clean_tenant = _validate_identifier(tenant_id, "tenant_id")
        clean_actor = _validate_identifier(actor_id, "actor_id")
        request = validate_pwa_payload(payload)
        return self._service.sync_device(
            tenant_id=clean_tenant,
            actor_id=clean_actor,
            request=request,
        )


def execute_r40_f34(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F34 using the default OfflineFirstPwaAdapter."""
    adapter = OfflineFirstPwaAdapter()
    return adapter.execute(
        tenant_id=tenant_id,
        actor_id=actor_id,
        payload=payload,
    )
