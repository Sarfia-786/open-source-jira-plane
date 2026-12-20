"""Adapter entrypoint for R40-F33 i18n, RTL, and compliance packs."""

from __future__ import annotations

from typing import Any

from ux.i18n.full_i18n_rtl_regional_compliance_pack_schema import (
    validate_i18n_payload,
)
from ux.i18n.full_i18n_rtl_regional_compliance_pack_service import (
    FullI18nRtlComplianceService,
)


def _validate_identifier(value: str, name: str) -> str:
    """Ensure tenant or actor identifier is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class FullI18nRtlComplianceAdapter:
    """Adapter wiring schema validation and R40-F33 compilation service."""

    def __init__(
        self,
        service: FullI18nRtlComplianceService | None = None,
    ) -> None:
        self._service = service or FullI18nRtlComplianceService()

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate payload and execute R40-F33 compliance pack build."""
        clean_tenant = _validate_identifier(tenant_id, "tenant_id")
        clean_actor = _validate_identifier(actor_id, "actor_id")
        request = validate_i18n_payload(payload)
        return self._service.compile_pack(
            tenant_id=clean_tenant,
            actor_id=clean_actor,
            request=request,
        )


def execute_r40_f33(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F33 using the default FullI18nRtlComplianceAdapter."""
    adapter = FullI18nRtlComplianceAdapter()
    return adapter.execute(
        tenant_id=tenant_id,
        actor_id=actor_id,
        payload=payload,
    )
