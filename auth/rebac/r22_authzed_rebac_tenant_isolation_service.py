"""Service and stateless entrypoint for R40-F09 ReBAC tenant isolation."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from auth.rebac.r22_authzed_rebac_tenant_isolation_adapter import (
    TenantIsolationVerifier,
    TransactionalOutboxPlanner,
)
from auth.rebac.r22_authzed_rebac_tenant_isolation_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_rebac_isolation_payload,
)

SES2_FALLBACK_REASON = "ses2_circuit_open_or_pool_degraded"
SES2_FALLBACK_MODE = "deterministic_local"


def _sha256_hex(data: Any) -> str:
    """Return a 64-character SHA-256 hex digest of canonical JSON."""
    serialized = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


class R22ReBACIsolationService:
    """Executes fail-closed Authzed ReBAC tenant isolation and outbox sync."""

    def __init__(
        self,
        *,
        verifier: TenantIsolationVerifier | None = None,
        outbox_planner: TransactionalOutboxPlanner | None = None,
    ) -> None:
        self._verifier = verifier or TenantIsolationVerifier()
        self._outbox_planner = outbox_planner or TransactionalOutboxPlanner()

    def execute_rebac_isolation(
        self,
        tenant_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        version: int = 1,
        degraded_mode: bool = False,
    ) -> dict[str, Any]:
        """Validate, verify tenant boundaries, and plan outbox entries."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string")
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version < 1
        ):
            raise ValueError("version must be a positive integer")

        clean_tenant = tenant_id.strip()
        clean_idempotency = idempotency_key.strip()

        request = validate_rebac_isolation_payload(payload)
        payload_hash = _sha256_hex(request.to_canonical_dict())

        verification = self._verifier.verify(
            authenticated_tenant_id=clean_tenant,
            request=request,
        )
        outbox_entries = self._outbox_planner.plan(
            tenant_id=clean_tenant,
            idempotency_key=clean_idempotency,
            request=request,
            isolation_verified=verification.isolation_verified,
            version=version,
        )

        degraded_fallback_used = bool(degraded_mode)
        circuit_state = (
            "open" if degraded_fallback_used else verification.circuit_state
        )

        audit_material: dict[str, Any] = {
            "circuit_state": circuit_state,
            "degraded_fallback_used": degraded_fallback_used,
            "event_type": EVENT_TYPE,
            "feature_id": FEATURE_ID,
            "idempotency_key": clean_idempotency,
            "isolation_verified": verification.isolation_verified,
            "outbox_entries": outbox_entries,
            "payload_hash": payload_hash,
            "schema_version": SCHEMA_VERSION,
            "tenant_id": clean_tenant,
            "version": version,
            "violations": verification.violations,
        }
        if degraded_fallback_used:
            audit_material["fallback_reason"] = SES2_FALLBACK_REASON
            audit_material["fallback_mode"] = SES2_FALLBACK_MODE

        audit_checksum = _sha256_hex(audit_material)

        result: dict[str, Any] = {
            "audit_checksum": audit_checksum,
            "circuit_state": circuit_state,
            "degraded_fallback_used": degraded_fallback_used,
            "event_type": EVENT_TYPE,
            "feature_id": FEATURE_ID,
            "idempotency_key": clean_idempotency,
            "isolation_verified": verification.isolation_verified,
            "outbox_entries": outbox_entries,
            "payload_hash": payload_hash,
            "schema_version": SCHEMA_VERSION,
            "tenant_id": clean_tenant,
            "version": version,
            "violations": verification.violations,
        }
        if degraded_fallback_used:
            result["fallback_reason"] = SES2_FALLBACK_REASON
            result["fallback_mode"] = SES2_FALLBACK_MODE
        return result


def execute_rebac_isolation(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Stateless module-level entrypoint for R40-F09 ReBAC isolation."""
    service = R22ReBACIsolationService()
    return service.execute_rebac_isolation(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
        degraded_mode=degraded_mode,
    )
