"""Adapter entrypoints for R40-F37 cross-org federated sharing."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

_SERVICE_MODULE_NAME = (
    "_kestrel_r40_f37_cross_org_federated_sharing_data_marketplace_service"
)


def _load_sibling(module_name: str, filename: str) -> ModuleType:
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load sibling module: {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_service = _load_sibling(
    _SERVICE_MODULE_NAME,
    "cross_org_federated_sharing_data_marketplace_service.py",
)

EVENT_TYPE: str = _service.EVENT_TYPE
FEATURE_ID: str = _service.FEATURE_ID
SCHEMA_VERSION: str = _service.SCHEMA_VERSION
SLA_NEGOTIATION_MS: float = _service.SLA_NEGOTIATION_MS
run_federated_sharing_handshake = _service.run_federated_sharing_handshake
validate_federation_payload = _service.validate_federation_payload


class FederatedSharingAdapter:
    """Adapter wrapping the R40-F37 federated sharing handshake service."""

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute R40-F37 handshake for the tenant, actor, and key."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise ValueError("actor_id must be a non-empty string")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string")
        return run_federated_sharing_handshake(
            tenant_id.strip(),
            actor_id.strip(),
            idempotency_key.strip(),
            payload,
        )


_DEFAULT_ADAPTER = FederatedSharingAdapter()


def execute_r40_f37(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F37 using the default adapter instance."""
    return _DEFAULT_ADAPTER.execute(
        tenant_id,
        actor_id,
        idempotency_key,
        payload,
    )


__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "FederatedSharingAdapter",
    "SCHEMA_VERSION",
    "SLA_NEGOTIATION_MS",
    "execute_r40_f37",
    "validate_federation_payload",
]
