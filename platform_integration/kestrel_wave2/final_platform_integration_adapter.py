"""Adapter entrypoint for R40-F40 final platform integration."""

from __future__ import annotations

from typing import Any

from .final_platform_integration_schema import (
    validate_integration_payload,
    validate_invocation_metadata,
)
from .final_platform_integration_service import build_integration_plan


def execute_r40_f40(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate and execute the R40-F40 final platform integration plan."""
    clean_tenant, clean_actor, clean_idem = validate_invocation_metadata(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
    )
    validated_request = validate_integration_payload(payload)
    return build_integration_plan(
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_idem,
        request=validated_request,
    )
