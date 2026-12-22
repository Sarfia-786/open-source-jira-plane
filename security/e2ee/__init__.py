"""Zero-knowledge E2EE vault mode package (R40-F18)."""

from .r08_zero_knowledge_e2ee_sensitive_vault_mode_adapter import (
    RELATION_RANK,
    build_aad,
    derive_tenant_key,
    evaluate_rebac,
    seal_envelope,
    verify_envelope,
)
from .r08_zero_knowledge_e2ee_sensitive_vault_mode_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    MUTATING_RELATIONS,
    SCHEMA_VERSION,
    VALID_RELATIONS,
    RelationshipTuple,
    VaultInput,
    validate_vault_payload,
)
from .r08_zero_knowledge_e2ee_sensitive_vault_mode_service import (
    execute_e2ee_vault,
)

__all__ = [
    "ENTITY_TABLE",
    "EVENT_TYPE",
    "FEATURE_ID",
    "MUTATING_RELATIONS",
    "RELATION_RANK",
    "SCHEMA_VERSION",
    "VALID_RELATIONS",
    "RelationshipTuple",
    "VaultInput",
    "build_aad",
    "derive_tenant_key",
    "evaluate_rebac",
    "execute_e2ee_vault",
    "seal_envelope",
    "validate_vault_payload",
    "verify_envelope",
]
