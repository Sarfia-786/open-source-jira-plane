"""Adapter for R40-F12 R22 capability verification, HITL, and SES-2 policy."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

CAPABILITY_SECRET_ENV = "PLANE_MCP_CAPABILITY_SECRET"
DEGRADED_FALLBACK_REASON = "ses2_mcp_degraded_read_only"
READ_ONLY_ACTIONS = frozenset(
    {"read", "list", "get", "view", "search", "inspect", "describe"}
)


@dataclass(frozen=True)
class PolicyDecision:
    """Outcome of HITL state machine and SES-2 degraded-mode policy."""

    execution_status: str
    executed: bool
    degraded_fallback_used: bool
    fallback_reason: str | None


def mint_capability_token(
    *,
    tenant_id: str,
    tool_name: str,
    required_capability: str,
    secret: str | None = None,
) -> str:
    """Mint an HMAC-SHA256 capability token bound to tenant, tool, and cap."""
    resolved_secret = (
        secret
        if secret is not None
        else os.environ.get(CAPABILITY_SECRET_ENV, "")
    )
    material = f"{tenant_id}:{tool_name}:{required_capability}".encode("utf-8")
    return hmac.new(
        resolved_secret.encode("utf-8"), material, hashlib.sha256
    ).hexdigest()


def verify_r22_capability(
    *,
    tenant_id: str,
    tool_name: str,
    required_capability: str,
    granted_capabilities: tuple[str, ...],
    capability_token: str | None,
) -> bool:
    """Verify R22 capability grant and optional HMAC-SHA256 token."""
    if required_capability not in granted_capabilities:
        raise PermissionError("Missing required R22 MCP capability.")

    if capability_token is not None:
        secret = os.environ.get(CAPABILITY_SECRET_ENV, "")
        if not secret:
            raise PermissionError(
                "Invalid MCP capability token: signing secret not configured."
            )
        secret_bytes = secret.encode("utf-8")
        full_sig = hmac.new(
            secret_bytes,
            f"{tenant_id}:{tool_name}:{required_capability}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        scoped_sig = hmac.new(
            secret_bytes,
            f"{tenant_id}:{required_capability}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not (
            hmac.compare_digest(full_sig, capability_token)
            or hmac.compare_digest(scoped_sig, capability_token)
        ):
            raise PermissionError("Invalid MCP capability token signature.")

    return True


def is_read_only_capability(capability: str) -> bool:
    """Return True if the capability represents a read-only operation."""
    action = capability.rsplit(":", maxsplit=1)[-1].strip().lower()
    return action in READ_ONLY_ACTIONS


def evaluate_execution_policy(
    *,
    required_capability: str,
    requires_hitl_approval: bool,
    hitl_approval_state: str,
    degraded_mode: bool = False,
) -> PolicyDecision:
    """Resolve HITL approval state machine and SES-2 degraded-mode policy."""
    if degraded_mode and not is_read_only_capability(required_capability):
        return PolicyDecision(
            execution_status="BLOCKED_DEGRADED_READ_ONLY",
            executed=False,
            degraded_fallback_used=True,
            fallback_reason=DEGRADED_FALLBACK_REASON,
        )

    fallback_reason = DEGRADED_FALLBACK_REASON if degraded_mode else None

    if requires_hitl_approval:
        if hitl_approval_state in ("none", "pending_approval"):
            return PolicyDecision(
                execution_status="PENDING_APPROVAL",
                executed=False,
                degraded_fallback_used=degraded_mode,
                fallback_reason=fallback_reason,
            )
        if hitl_approval_state == "rejected":
            return PolicyDecision(
                execution_status="REJECTED",
                executed=False,
                degraded_fallback_used=degraded_mode,
                fallback_reason=fallback_reason,
            )
        return PolicyDecision(
            execution_status="EXECUTED",
            executed=True,
            degraded_fallback_used=degraded_mode,
            fallback_reason=fallback_reason,
        )

    return PolicyDecision(
        execution_status="EXECUTED",
        executed=True,
        degraded_fallback_used=degraded_mode,
        fallback_reason=fallback_reason,
    )
