"""Service layer for R40-F27 SSO, SCIM ReBAC sync, and audit chaining."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from typing import Any

from enterprise.sso.sso_saml_oidc_scim_immutable_audit_log_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_PROPAGATION_MS,
    ScimGroupBinding,
    validate_non_empty_str,
    validate_sso_scim_payload,
)

_CACHED_ATTESTATION_SECRET: bytes | None = None


def _get_attestation_secret(secret: bytes | None = None) -> bytes:
    """Return explicit secret, env secret, or cached random 32-byte key."""
    global _CACHED_ATTESTATION_SECRET
    if secret is not None:
        return secret
    env_secret = os.environ.get("KESTREL_SSO_ATTESTATION_SECRET")
    if env_secret:
        return env_secret.encode("utf-8")
    if _CACHED_ATTESTATION_SECRET is None:
        _CACHED_ATTESTATION_SECRET = secrets.token_bytes(32)
    return _CACHED_ATTESTATION_SECRET


def canonical_json(data: Any) -> str:
    """Serialize data deterministically for cryptographic hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def derive_subject_id(issuer: str, subject_email: str) -> str:
    """Derive a deterministic subject identifier from issuer and email."""
    material = f"{issuer.strip()}:{subject_email.strip().lower()}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]


def map_scim_groups_to_rebac_tuples(
    *,
    subject_id: str,
    scim_groups: tuple[ScimGroupBinding, ...],
    operation: str,
) -> list[dict[str, str]]:
    """Atomically map SCIM groups to deterministic R22 ReBAC tuples."""
    action = "write" if operation == "upsert" else "delete"
    tuples = [
        {
            "object": f"workspace:{binding.workspace_id}",
            "relation": binding.role,
            "subject": f"user:{subject_id}",
            "action": action,
        }
        for binding in scim_groups
    ]
    tuples.sort(
        key=lambda item: (
            item["object"],
            item["relation"],
            item["subject"],
            item["action"],
        )
    )
    return tuples


def sign_assertion_attestation(
    attestation_payload: dict[str, Any],
    *,
    secret: bytes | None = None,
) -> str:
    """Compute an HMAC-SHA256 assertion attestation signature."""
    key = _get_attestation_secret(secret)
    body = canonical_json(attestation_payload).encode("utf-8")
    return hmac.new(key, body, hashlib.sha256).hexdigest()


def verify_assertion_attestation(
    attestation_payload: dict[str, Any],
    signature_hex: str,
    *,
    secret: bytes | None = None,
) -> bool:
    """Verify an HMAC-SHA256 assertion attestation in constant time."""
    if not isinstance(signature_hex, str) or not signature_hex:
        return False
    expected = sign_assertion_attestation(
        attestation_payload,
        secret=secret,
    )
    return hmac.compare_digest(signature_hex, expected)


def compute_chained_audit_hash(
    prev_audit_hash: str,
    entry: dict[str, Any],
) -> str:
    """Compute SHA-256 hash-chained immutable audit entry digest."""
    raw = f"{prev_audit_hash}{canonical_json(entry)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def process_sso_scim_audit(
    *,
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
    attestation_secret: bytes | None = None,
) -> dict[str, Any]:
    """Execute R40-F27 SSO assertion attestation, SCIM sync, and audit log."""
    tenant = validate_non_empty_str(tenant_id, "tenant_id")
    actor = validate_non_empty_str(actor_id, "actor_id")
    req = validate_sso_scim_payload(payload)

    subject_id = derive_subject_id(req.issuer, req.subject_email)
    rebac_tuples = map_scim_groups_to_rebac_tuples(
        subject_id=subject_id,
        scim_groups=req.scim_groups,
        operation=req.operation,
    )

    attestation_payload = {
        "feature_id": FEATURE_ID,
        "tenant_id": tenant,
        "actor_id": actor,
        "idp_protocol": req.idp_protocol,
        "issuer": req.issuer,
        "subject_id": subject_id,
        "operation": req.operation,
        "rebac_tuples": rebac_tuples,
    }
    attestation_hmac = sign_assertion_attestation(
        attestation_payload,
        secret=attestation_secret,
    )
    attestation_verified = verify_assertion_attestation(
        attestation_payload,
        attestation_hmac,
        secret=attestation_secret,
    )

    audit_entry = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant,
        "actor_id": actor,
        "idp_protocol": req.idp_protocol,
        "issuer": req.issuer,
        "subject_id": subject_id,
        "operation": req.operation,
        "tuple_count": len(rebac_tuples),
        "attestation_hmac": attestation_hmac,
    }
    audit_hash = compute_chained_audit_hash(
        req.prev_audit_hash,
        audit_entry,
    )

    sla_met = req.measured_propagation_ms < SLA_PROPAGATION_MS
    event_time = datetime.now(timezone.utc).isoformat()
    cloudevent = {
        "specversion": "1.0",
        "id": audit_hash[:32],
        "source": f"urn:kestrel:tenant:{tenant}:enterprise:sso",
        "type": EVENT_TYPE,
        "datacontenttype": "application/json",
        "time": event_time,
        "subject": f"user:{subject_id}",
        "data": {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "actor_id": actor,
            "idp_protocol": req.idp_protocol,
            "issuer": req.issuer,
            "subject_id": subject_id,
            "operation": req.operation,
            "tuple_count": len(rebac_tuples),
            "attestation_verified": attestation_verified,
            "audit_hash": audit_hash,
            "prev_audit_hash": req.prev_audit_hash,
            "sla_met": sla_met,
            "measured_propagation_ms": req.measured_propagation_ms,
        },
    }

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "tenant_id": tenant,
        "actor_id": actor,
        "idp_protocol": req.idp_protocol,
        "issuer": req.issuer,
        "subject_id": subject_id,
        "operation": req.operation,
        "rebac_tuples": rebac_tuples,
        "tuple_count": len(rebac_tuples),
        "attestation_hmac": attestation_hmac,
        "attestation_verified": attestation_verified,
        "audit_hash": audit_hash,
        "prev_audit_hash": req.prev_audit_hash,
        "sla_met": sla_met,
        "measured_propagation_ms": req.measured_propagation_ms,
        "cloudevent": cloudevent,
    }
