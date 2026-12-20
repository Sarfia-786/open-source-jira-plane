"""Adapter entrypoint for R40-F39 standalone desktop application."""

from __future__ import annotations

from typing import Any

from apps.standalone_desktop.standalone_desktop_application_schema import (
    validate_standalone_desktop_payload,
)
from apps.standalone_desktop.standalone_desktop_application_service import (
    StandaloneDesktopApplicationService,
)


def _validate_identifier(value: str, name: str) -> str:
    """Ensure a request identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class StandaloneDesktopApplicationAdapter:
    """Adapter wiring schema validation and R40-F39 desktop sync service."""

    def __init__(
        self,
        service: StandaloneDesktopApplicationService | None = None,
    ) -> None:
        self._service = service or StandaloneDesktopApplicationService()

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate payload and execute R40-F39 delta reconciliation."""
        clean_tenant = _validate_identifier(tenant_id, "tenant_id")
        clean_actor = _validate_identifier(actor_id, "actor_id")
        clean_key = _validate_identifier(idempotency_key, "idempotency_key")
        request = validate_standalone_desktop_payload(payload)
        return self._service.reconcile(
            tenant_id=clean_tenant,
            actor_id=clean_actor,
            idempotency_key=clean_key,
            request=request,
        )


def execute_r40_f39(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F39 using default StandaloneDesktopApplicationAdapter."""
    adapter = StandaloneDesktopApplicationAdapter()
    return adapter.execute(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        payload=payload,
    )
