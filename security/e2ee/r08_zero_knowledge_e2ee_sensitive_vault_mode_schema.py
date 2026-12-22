"""Schema and strict input validation for R40-F18 E2EE vault mode."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F18"
SCHEMA_VERSION = "contracts.auth.rebac.grpc.v1"
EVENT_TYPE = "com.kestrel.r40.r08_zero_knowledge_e2ee_sensitive_vault_mode.v1"
ENTITY_TABLE = "open_source_jira_plane_security_audit_ledger_f18"

VALID_RELATIONS: frozenset[str] = frozenset(
    {"viewer", "editor", "vault_admin", "owner"}
)
MUTATING_RELATIONS: frozenset[str] = frozenset(
    {"editor", "vault_admin", "owner"}
)


@dataclass(frozen=True)
class RelationshipTuple:
    """Validated Zanzibar relationship tuple."""

    subject: str
    relation: str
    object: str
    tenant_id: str


@dataclass(frozen=True)
class VaultInput:
    """Validated input payload for R40-F18."""

    vault_id: str
    actor_id: str
    required_relation: str
    relationships: tuple[RelationshipTuple, ...]
    key_epoch: int
    ciphertext_b64: str | None
    plaintext_preview: str | None


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def validate_vault_payload(payload: Any) -> VaultInput:
    """Validate and normalize the R40-F18 vault request payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    vault_id = _require_non_empty_str(payload.get("vault_id"), "vault_id")
    actor_id = _require_non_empty_str(payload.get("actor_id"), "actor_id")

    raw_relation = payload.get("required_relation", "editor")
    if (
        not isinstance(raw_relation, str)
        or raw_relation not in VALID_RELATIONS
    ):
        allowed = ", ".join(sorted(VALID_RELATIONS))
        raise ValueError(f"required_relation must be one of: {allowed}")

    raw_epoch = payload.get("key_epoch", 1)
    if isinstance(raw_epoch, bool) or not isinstance(raw_epoch, int):
        raise ValueError("key_epoch must be an integer >= 1")
    if raw_epoch < 1:
        raise ValueError("key_epoch must be an integer >= 1")

    raw_relationships = payload.get("relationships", [])
    if not isinstance(raw_relationships, list):
        raise ValueError("relationships must be a list of dicts")

    tuples: list[RelationshipTuple] = []
    for idx, entry in enumerate(raw_relationships):
        if not isinstance(entry, dict):
            raise ValueError(f"relationships[{idx}] must be a dict")
        tuples.append(
            RelationshipTuple(
                subject=_require_non_empty_str(
                    entry.get("subject"), f"relationships[{idx}].subject"
                ),
                relation=_require_non_empty_str(
                    entry.get("relation"), f"relationships[{idx}].relation"
                ),
                object=_require_non_empty_str(
                    entry.get("object"), f"relationships[{idx}].object"
                ),
                tenant_id=_require_non_empty_str(
                    entry.get("tenant_id"), f"relationships[{idx}].tenant_id"
                ),
            )
        )

    raw_ct = payload.get("ciphertext_b64")
    ciphertext_b64: str | None = None
    if raw_ct is not None:
        ciphertext_b64 = _require_non_empty_str(raw_ct, "ciphertext_b64")
        try:
            base64.b64decode(ciphertext_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("ciphertext_b64 must be valid base64") from exc

    raw_preview = payload.get("plaintext_preview")
    plaintext_preview: str | None = None
    if raw_preview is not None:
        if not isinstance(raw_preview, str):
            raise ValueError("plaintext_preview must be a string")
        plaintext_preview = raw_preview

    return VaultInput(
        vault_id=vault_id,
        actor_id=actor_id,
        required_relation=raw_relation,
        relationships=tuple(tuples),
        key_epoch=raw_epoch,
        ciphertext_b64=ciphertext_b64,
        plaintext_preview=plaintext_preview,
    )
