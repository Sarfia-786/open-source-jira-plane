"""Adapter entrypoint for R40-F27 SSO, SCIM, and immutable audit log."""

from __future__ import annotations

from typing import Any

from enterprise.sso.sso_saml_oidc_scim_immutable_audit_log_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_PROPAGATION_MS,
)
from enterprise.sso.sso_saml_oidc_scim_immutable_audit_log_service import (
    process_sso_scim_audit,
)


class SsoSamlOidcScimAuditAdapter:
    """Adapter wrapping the R40-F27 SSO, SCIM, and immutable audit service."""

    feature_id = FEATURE_ID
    schema_version = SCHEMA_VERSION
    event_type = EVENT_TYPE
    sla_propagation_ms = SLA_PROPAGATION_MS

    def __init__(
        self,
        *,
        attestation_secret: bytes | None = None,
    ) -> None:
        self._attestation_secret = attestation_secret

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute R40-F27 SSO/SCIM provisioning and audit chaining."""
        return process_sso_scim_audit(
            tenant_id=tenant_id,
            actor_id=actor_id,
            payload=payload,
            attestation_secret=self._attestation_secret,
        )


def execute_r40_f27(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Module-level entrypoint for R40-F27 SSO/SCIM audit execution."""
    return SsoSamlOidcScimAuditAdapter().execute(tenant_id, actor_id, payload)
