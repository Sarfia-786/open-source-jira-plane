"""Adapter layer for R40-F31 air-gapped sovereign Docker/Helm bundle."""

from __future__ import annotations

from typing import Any

from .air_gapped_sovereign_docker_helm_bundle_service import (
    AirGappedSovereignBundleService,
)


class AirGappedSovereignBundleAdapter:
    """Adapter exposing the R40-F31 bundle service behind execute()."""

    def __init__(
        self, service: AirGappedSovereignBundleService | None = None
    ) -> None:
        self._service = service or AirGappedSovereignBundleService()

    def execute(
        self, tenant_id: str, actor_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Execute R40-F31 reconciliation and return structured result."""
        return self._service.process(tenant_id, actor_id, payload)


def execute_r40_f31(
    tenant_id: str, actor_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Module-level convenience entrypoint for R40-F31."""
    return AirGappedSovereignBundleAdapter().execute(
        tenant_id, actor_id, payload
    )
