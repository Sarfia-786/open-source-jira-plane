"""Service layer for R40-F12 Typed MCP Server & Tool-Schema Contract."""

from __future__ import annotations

import time
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

from api.mcp.typed_mcp_server_tool_schema_contract_adapter import (
    evaluate_execution_policy,
    verify_r22_capability,
)
from api.mcp.typed_mcp_server_tool_schema_contract_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    validate_mcp_payload,
)

GENESIS_CHECKSUM = "0" * 64
POLICY_PROXY_SLA_MS = 8.0


def execute_mcp_gateway(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Execute R40-F12 typed MCP schema, R22 capability, and HITL gateway."""
    start_perf = time.perf_counter()

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("'tenant_id' must be a non-empty string.")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("'idempotency_key' must be a non-empty string.")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ValueError("'version' must be a positive integer.")

    cleaned_tenant = tenant_id.strip()
    cleaned_key = idempotency_key.strip()

    req = validate_mcp_payload(payload)
    capability_verified = verify_r22_capability(
        tenant_id=cleaned_tenant,
        tool_name=req.tool_name,
        required_capability=req.required_capability,
        granted_capabilities=req.granted_capabilities,
        capability_token=req.capability_token,
    )
    decision = evaluate_execution_policy(
        required_capability=req.required_capability,
        requires_hitl_approval=req.requires_hitl_approval,
        hitl_approval_state=req.hitl_approval_state,
        degraded_mode=degraded_mode,
    )

    policy_proxy_overhead_ms = round(
        (time.perf_counter() - start_perf) * 1000.0, 4
    )
    sla_under_8ms = policy_proxy_overhead_ms < POLICY_PROXY_SLA_MS

    payload_hash = compute_payload_hash(payload)
    audit_checksum = compute_chained_checksum(
        prev_checksum=GENESIS_CHECKSUM,
        tenant_id=cleaned_tenant,
        idempotency_key=cleaned_key,
        status=decision.execution_status,
        payload_hash=payload_hash,
        step_index=version,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "tool_name": req.tool_name,
        "required_capability": req.required_capability,
        "schema_valid": True,
        "capability_verified": capability_verified,
        "execution_status": decision.execution_status,
        "executed": decision.executed,
        "hitl_state": req.hitl_approval_state,
        "policy_proxy_overhead_ms": policy_proxy_overhead_ms,
        "sla_under_8ms": sla_under_8ms,
        "degraded_fallback_used": decision.degraded_fallback_used,
        "fallback_reason": decision.fallback_reason,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
