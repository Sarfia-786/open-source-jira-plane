"""Schema and validation for R22 Fine-Grained ReBAC Permissions (R40-F02)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
FEATURE_ID = "R40-F02"
EVENT_TYPE = "com.kestrel.r40.r22_fine_grained_rebac_permissions.v1"
ENDPOINT_PATH = (
    "/api/v2/open_source_jira_plane/" "r22-fine-grained-rebac-permissions"
)
ENTITY_TABLE = "open_source_jira_plane_core_f02_state_f02"

MAX_TUPLES = 512
MAX_BATCH_CHECKS = 256
MIN_BATCH_LIMIT = 1
DEFAULT_BATCH_LIMIT = 64
MAX_IDENTIFIER_LENGTH = 128

VALID_PERMISSIONS: frozenset[str] = frozenset(
    {"owner", "admin", "editor", "member", "viewer"}
)
VALID_RELATIONS: frozenset[str] = frozenset(
    {"owner", "admin", "editor", "member", "viewer", "parent"}
)


class ReBACValidationError(ValueError):
    """Structured validation error for ReBAC permission payloads."""

    def __init__(
        self,
        message: str,
        code: str = "INVALID_REBAC_PAYLOAD",
        http_status: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


@dataclass(frozen=True, slots=True)
class RelationTuple:
    """Directed relationship tuple in a fine-grained ReBAC graph."""

    object_type: str
    object_id: str
    relation: str
    subject_type: str
    subject_id: str

    def to_dict(self) -> dict[str, str]:
        """Serialize tuple into a deterministic dictionary."""
        return {
            "object_type": self.object_type,
            "object_id": self.object_id,
            "relation": self.relation,
            "subject_type": self.subject_type,
            "subject_id": self.subject_id,
        }


@dataclass(frozen=True, slots=True)
class PermissionCheck:
    """Single permission check request against a ReBAC graph."""

    object_type: str
    object_id: str
    permission: str
    subject_id: str

    def to_dict(self) -> dict[str, str]:
        """Serialize check into a deterministic dictionary."""
        return {
            "object_type": self.object_type,
            "object_id": self.object_id,
            "permission": self.permission,
            "subject_id": self.subject_id,
        }


@dataclass(frozen=True, slots=True)
class ReBACRequest:
    """Validated request envelope for ReBAC batch permission evaluation."""

    schema_version: str
    namespace: str
    tuples: tuple[RelationTuple, ...]
    checks: tuple[PermissionCheck, ...]
    zed_token: str | None = None
    batch_limit: int = DEFAULT_BATCH_LIMIT

    def to_canonical_dict(self) -> dict[str, Any]:
        """Serialize request into a canonical dictionary for hashing."""
        return {
            "schema_version": self.schema_version,
            "namespace": self.namespace,
            "tuples": [item.to_dict() for item in self.tuples],
            "checks": [item.to_dict() for item in self.checks],
            "zed_token": self.zed_token,
            "batch_limit": self.batch_limit,
        }


def _require_non_empty_str(
    value: Any,
    field_name: str,
    code: str = "INVALID_FIELD",
) -> str:
    if not isinstance(value, str):
        raise ReBACValidationError(
            f"Field '{field_name}' must be a string.",
            code=code,
            http_status=400,
        )
    cleaned = value.strip()
    if not cleaned:
        raise ReBACValidationError(
            f"Field '{field_name}' must be a non-empty string.",
            code=code,
            http_status=400,
        )
    if len(cleaned) > MAX_IDENTIFIER_LENGTH:
        raise ReBACValidationError(
            (
                f"Field '{field_name}' exceeds maximum length "
                f"of {MAX_IDENTIFIER_LENGTH}."
            ),
            code="FIELD_TOO_LONG",
            http_status=400,
        )
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ReBACValidationError(
            f"Field '{field_name}' contains invalid control characters.",
            code=code,
            http_status=400,
        )
    return cleaned


def _validate_tuple_item(raw: Any, index: int) -> RelationTuple:
    if not isinstance(raw, dict):
        raise ReBACValidationError(
            f"tuples[{index}] must be an object.",
            code="INVALID_TUPLE",
            http_status=400,
        )
    object_type = _require_non_empty_str(
        raw.get("object_type"),
        f"tuples[{index}].object_type",
        code="INVALID_TUPLE",
    )
    object_id = _require_non_empty_str(
        raw.get("object_id"),
        f"tuples[{index}].object_id",
        code="INVALID_TUPLE",
    )
    relation = _require_non_empty_str(
        raw.get("relation"),
        f"tuples[{index}].relation",
        code="INVALID_RELATION",
    )
    if relation not in VALID_RELATIONS:
        allowed = ", ".join(sorted(VALID_RELATIONS))
        raise ReBACValidationError(
            (
                f"tuples[{index}].relation '{relation}' is invalid; "
                f"expected one of: {allowed}."
            ),
            code="INVALID_RELATION",
            http_status=400,
        )
    subject_type = _require_non_empty_str(
        raw.get("subject_type"),
        f"tuples[{index}].subject_type",
        code="INVALID_TUPLE",
    )
    subject_id = _require_non_empty_str(
        raw.get("subject_id"),
        f"tuples[{index}].subject_id",
        code="INVALID_TUPLE",
    )
    return RelationTuple(
        object_type=object_type,
        object_id=object_id,
        relation=relation,
        subject_type=subject_type,
        subject_id=subject_id,
    )


def _validate_check_item(raw: Any, index: int) -> PermissionCheck:
    if not isinstance(raw, dict):
        raise ReBACValidationError(
            f"checks[{index}] must be an object.",
            code="INVALID_CHECK",
            http_status=400,
        )
    object_type = _require_non_empty_str(
        raw.get("object_type"),
        f"checks[{index}].object_type",
        code="INVALID_CHECK",
    )
    object_id = _require_non_empty_str(
        raw.get("object_id"),
        f"checks[{index}].object_id",
        code="INVALID_CHECK",
    )
    permission = _require_non_empty_str(
        raw.get("permission"),
        f"checks[{index}].permission",
        code="INVALID_PERMISSION",
    )
    if permission not in VALID_PERMISSIONS:
        allowed = ", ".join(sorted(VALID_PERMISSIONS))
        raise ReBACValidationError(
            (
                f"checks[{index}].permission '{permission}' is invalid; "
                f"expected one of: {allowed}."
            ),
            code="INVALID_PERMISSION",
            http_status=400,
        )
    subject_id = _require_non_empty_str(
        raw.get("subject_id"),
        f"checks[{index}].subject_id",
        code="INVALID_CHECK",
    )
    return PermissionCheck(
        object_type=object_type,
        object_id=object_id,
        permission=permission,
        subject_id=subject_id,
    )


def validate_rebac_payload(payload: dict[str, Any]) -> ReBACRequest:
    """Strictly validate an incoming ReBAC evaluation payload."""
    if not isinstance(payload, dict):
        raise ReBACValidationError(
            "Payload must be a JSON object.",
            code="INVALID_PAYLOAD_TYPE",
            http_status=400,
        )

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ReBACValidationError(
            (
                f"Unsupported schema_version '{schema_version}'; "
                f"expected '{SCHEMA_VERSION}'."
            ),
            code="INVALID_SCHEMA_VERSION",
            http_status=400,
        )

    namespace = _require_non_empty_str(
        payload.get("namespace"),
        "namespace",
        code="INVALID_NAMESPACE",
    )

    raw_tuples = payload.get("tuples")
    if not isinstance(raw_tuples, (list, tuple)):
        raise ReBACValidationError(
            "Field 'tuples' must be a list of relation tuples.",
            code="INVALID_TUPLES",
            http_status=400,
        )
    if len(raw_tuples) > MAX_TUPLES:
        raise ReBACValidationError(
            f"Field 'tuples' exceeds maximum of {MAX_TUPLES} items.",
            code="MAX_TUPLES_EXCEEDED",
            http_status=400,
        )
    validated_tuples = tuple(
        _validate_tuple_item(item, idx) for idx, item in enumerate(raw_tuples)
    )

    raw_checks = payload.get("checks")
    if not isinstance(raw_checks, (list, tuple)):
        raise ReBACValidationError(
            "Field 'checks' must be a list of permission checks.",
            code="INVALID_CHECKS",
            http_status=400,
        )
    if len(raw_checks) > MAX_BATCH_CHECKS:
        raise ReBACValidationError(
            f"Field 'checks' exceeds maximum of {MAX_BATCH_CHECKS} items.",
            code="MAX_BATCH_CHECKS_EXCEEDED",
            http_status=400,
        )
    validated_checks = tuple(
        _validate_check_item(item, idx) for idx, item in enumerate(raw_checks)
    )

    raw_zed_token = payload.get("zed_token")
    zed_token: str | None = None
    if raw_zed_token is not None:
        zed_token = _require_non_empty_str(
            raw_zed_token,
            "zed_token",
            code="INVALID_ZED_TOKEN",
        )

    raw_batch_limit = payload.get("batch_limit", DEFAULT_BATCH_LIMIT)
    if isinstance(raw_batch_limit, bool) or not isinstance(
        raw_batch_limit, int
    ):
        raise ReBACValidationError(
            "Field 'batch_limit' must be an integer.",
            code="INVALID_BATCH_LIMIT",
            http_status=400,
        )
    if raw_batch_limit < MIN_BATCH_LIMIT or raw_batch_limit > MAX_BATCH_CHECKS:
        raise ReBACValidationError(
            (
                f"Field 'batch_limit' must be between "
                f"{MIN_BATCH_LIMIT} and {MAX_BATCH_CHECKS}."
            ),
            code="INVALID_BATCH_LIMIT",
            http_status=400,
        )

    return ReBACRequest(
        schema_version=schema_version,
        namespace=namespace,
        tuples=validated_tuples,
        checks=validated_checks,
        zed_token=zed_token,
        batch_limit=raw_batch_limit,
    )


def compute_payload_hash(request: ReBACRequest) -> str:
    """Compute canonical SHA-256 hex digest for a validated ReBACRequest."""
    canonical = json.dumps(
        request.to_canonical_dict(),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def compute_zed_token(
    tenant_id: str,
    payload_hash: str,
    version: int,
) -> str:
    """Compute deterministic SHA-256 ZedToken in format 'zt_<32-hex>'."""
    clean_tenant = _require_non_empty_str(
        tenant_id,
        "tenant_id",
        code="INVALID_TENANT_ID",
    )
    clean_hash = _require_non_empty_str(
        payload_hash,
        "payload_hash",
        code="INVALID_PAYLOAD_HASH",
    )
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 0
    ):
        raise ReBACValidationError(
            "Field 'version' must be a non-negative integer.",
            code="INVALID_VERSION",
            http_status=400,
        )
    material = (
        f"{SCHEMA_VERSION}|{clean_tenant}|{clean_hash}|{version}"
    ).encode("utf-8")
    digest = hashlib.sha256(material).hexdigest()
    return f"zt_{digest[:32]}"
