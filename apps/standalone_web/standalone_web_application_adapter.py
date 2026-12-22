"""Adapter entrypoint for R40-F38 standalone web application."""

from __future__ import annotations

from typing import Any

from apps.standalone_web.standalone_web_application_schema import (
    validate_standalone_web_payload,
)
from apps.standalone_web.standalone_web_application_service import (
    StandaloneWebApplicationService,
)


def _validate_identifier(value: str, name: str) -> str:
    """Ensure a request identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class StandaloneWebApplicationAdapter:
    """Adapter wiring schema validation and R40-F38 web shell service."""

    def __init__(
        self,
        service: StandaloneWebApplicationService | None = None,
    ) -> None:
        self._service = service or StandaloneWebApplicationService()

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate payload and execute R40-F38 manifest generation."""
        clean_tenant = _validate_identifier(tenant_id, "tenant_id")
        clean_actor = _validate_identifier(actor_id, "actor_id")
        clean_key = _validate_identifier(idempotency_key, "idempotency_key")
        request = validate_standalone_web_payload(payload)
        return self._service.build_manifest(
            tenant_id=clean_tenant,
            actor_id=clean_actor,
            idempotency_key=clean_key,
            request=request,
        )


def execute_r40_f38(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F38 using the default StandaloneWebApplicationAdapter."""
    adapter = StandaloneWebApplicationAdapter()
    return adapter.execute(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        payload=payload,
    )
