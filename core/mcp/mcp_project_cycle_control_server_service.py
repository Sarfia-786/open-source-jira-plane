"""R40-F08 MCP Project & Cycle Control Server service entrypoint."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from core.mcp.mcp_project_cycle_control_server_adapter import (
    CapabilityIsolateScheduler,
    ToolManifestRegistry,
)
from core.mcp.mcp_project_cycle_control_server_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_mcp_control_payload,
)

SES2_FALLBACK_REASON = "ses2_circuit_open_or_pool_degraded"
SES2_FALLBACK_MODE = "deterministic_local"


def _sha256_hex(data: Any) -> str:
    """Compute a 64-character lowercase SHA-256 hex digest."""
    canonical = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _validate_non_empty_str(value: Any, *, field_name: str) -> str:
    """Ensure an identifier argument is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


class MCPProjectCycleControlService:
    """Stateless orchestrator for R40-F08 MCP Project & Cycle Control."""

    def __init__(
        self,
        *,
        scheduler: CapabilityIsolateScheduler | None = None,
        registry: ToolManifestRegistry | None = None,
    ) -> None:
        self._scheduler = scheduler or CapabilityIsolateScheduler()
        self._registry = registry or ToolManifestRegistry()

    def execute_mcp_control(
        self,
        tenant_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        version: int = 1,
        degraded_mode: bool = False,
    ) -> dict[str, Any]:
        """Validate, schedule, and return an audited MCP control response."""
        clean_tenant_id = _validate_non_empty_str(
            tenant_id,
            field_name="tenant_id",
        )
        clean_idempotency_key = _validate_non_empty_str(
            idempotency_key,
            field_name="idempotency_key",
        )
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValueError("version must be a positive integer")
        if version < 1:
            raise ValueError("version must be >= 1")

        request = validate_mcp_control_payload(payload)
        isolate_plan = self._scheduler.schedule_isolate(
            request,
            tenant_id=clean_tenant_id,
        )
        tool_manifest = self._registry.build_manifest(
            server_name=request.server_name,
            abi_version=request.abi_version,
            tools=request.tools,
            version=version,
        )

        degraded_fallback_used = bool(degraded_mode)
        if degraded_fallback_used:
            isolate_plan = {
                **isolate_plan,
                "isolation_mode": "deterministic_local_fallback",
            }

        payload_hash = _sha256_hex(request.to_dict())
        audit_envelope: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "tenant_id": clean_tenant_id,
            "idempotency_key": clean_idempotency_key,
            "version": version,
            "server_name": request.server_name,
            "abi_version": request.abi_version,
            "abi_lens_hash": isolate_plan["abi_lens_hash"],
            "manifest_hash": tool_manifest["manifest_hash"],
            "degraded_fallback_used": degraded_fallback_used,
            "payload_hash": payload_hash,
        }
        if degraded_fallback_used:
            audit_envelope["fallback_reason"] = SES2_FALLBACK_REASON
            audit_envelope["fallback_mode"] = SES2_FALLBACK_MODE

        audit_checksum = _sha256_hex(audit_envelope)

        result: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "tenant_id": clean_tenant_id,
            "idempotency_key": clean_idempotency_key,
            "version": version,
            "server_name": request.server_name,
            "abi_version": request.abi_version,
            "isolate_plan": isolate_plan,
            "tool_manifest": tool_manifest,
            "quota_enforced": bool(isolate_plan["quota_enforced"]),
            "degraded_fallback_used": degraded_fallback_used,
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
        }
        if degraded_fallback_used:
            result["fallback_reason"] = SES2_FALLBACK_REASON
            result["fallback_mode"] = SES2_FALLBACK_MODE
        return result


def execute_mcp_control(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Stateless module-level entrypoint for R40-F08 MCP control execution."""
    service = MCPProjectCycleControlService()
    return service.execute_mcp_control(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
        degraded_mode=degraded_mode,
    )
