"""Schema and validation for R40-F27 SSO, SCIM, and immutable audit log."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F27"
SCHEMA_VERSION = "contracts.auth.rebac.grpc.v1"
EVENT_TYPE = "com.kestrel.r40.sso_saml_oidc_scim_immutable_audit_log.v1"
SLA_PROPAGATION_MS = 50.0
ALLOWED_IDP_PROTOCOLS = frozenset({"saml2", "oidc"})
ALLOWED_SCIM_ROLES = frozenset({"owner", "admin", "member", "viewer"})
ALLOWED_OPERATIONS = frozenset({"upsert", "deprovision"})
HEX_CHARS = frozenset("0123456789abcdefABCDEF")


@dataclass(frozen=True)
class ScimGroupBinding:
    """Validated SCIM group-to-workspace role binding."""

    group_id: str
    role: str
    workspace_id: str


@dataclass(frozen=True)
class SsoScimAuditPayload:
    """Validated payload for R40-F27 SSO/SCIM audit execution."""

    idp_protocol: str
    issuer: str
    subject_email: str
    scim_groups: tuple[ScimGroupBinding, ...]
    operation: str = "upsert"
    prev_audit_hash: str = "0" * 64
    measured_propagation_ms: float = 12.0


def validate_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that value is a non-empty string after stripping."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def validate_hex_sha256(value: Any, field_name: str) -> str:
    """Validate that value is a 64-character hexadecimal SHA-256 string."""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or not all(ch in HEX_CHARS for ch in value)
    ):
        raise ValueError(f"{field_name} must be a 64-char hex string")
    return value.lower()


def validate_sso_scim_payload(
    payload: dict[str, Any],
) -> SsoScimAuditPayload:
    """Validate an incoming R40-F27 payload dict."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    idp_protocol = payload.get("idp_protocol")
    if (
        not isinstance(idp_protocol, str)
        or idp_protocol not in ALLOWED_IDP_PROTOCOLS
    ):
        raise ValueError("idp_protocol must be 'saml2' or 'oidc'")

    issuer = validate_non_empty_str(payload.get("issuer"), "issuer")

    subject_email = validate_non_empty_str(
        payload.get("subject_email"),
        "subject_email",
    )
    parts = subject_email.split("@")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("subject_email must be a valid email address")

    raw_groups = payload.get("scim_groups")
    if not isinstance(raw_groups, list) or not raw_groups:
        raise ValueError("scim_groups must be a non-empty list")

    bindings: list[ScimGroupBinding] = []
    for item in raw_groups:
        if not isinstance(item, dict):
            raise ValueError("scim_groups entries must be dicts")
        group_id = validate_non_empty_str(
            item.get("group_id"),
            "scim_groups[].group_id",
        )
        role = item.get("role")
        if not isinstance(role, str) or role not in ALLOWED_SCIM_ROLES:
            raise ValueError(
                "scim_groups[].role must be one of "
                "'owner', 'admin', 'member', 'viewer'"
            )
        workspace_id = validate_non_empty_str(
            item.get("workspace_id"),
            "scim_groups[].workspace_id",
        )
        bindings.append(
            ScimGroupBinding(
                group_id=group_id,
                role=role,
                workspace_id=workspace_id,
            )
        )

    operation = payload.get("operation", "upsert")
    if not isinstance(operation, str) or operation not in ALLOWED_OPERATIONS:
        raise ValueError("operation must be 'upsert' or 'deprovision'")

    prev_audit_hash = validate_hex_sha256(
        payload.get("prev_audit_hash", "0" * 64),
        "prev_audit_hash",
    )

    raw_prop = payload.get("measured_propagation_ms", 12.0)
    if (
        isinstance(raw_prop, bool)
        or not isinstance(raw_prop, (int, float))
        or float(raw_prop) < 0.0
    ):
        raise ValueError("measured_propagation_ms must be a float >= 0")

    return SsoScimAuditPayload(
        idp_protocol=idp_protocol,
        issuer=issuer,
        subject_email=subject_email,
        scim_groups=tuple(bindings),
        operation=operation,
        prev_audit_hash=prev_audit_hash,
        measured_propagation_ms=float(raw_prop),
    )
