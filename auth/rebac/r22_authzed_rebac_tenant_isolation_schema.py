"""Schema and strict validation for R40-F09 ReBAC tenant isolation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "contracts.auth.rebac.grpc.v1"
FEATURE_ID = "R40-F09"
EVENT_TYPE = "com.kestrel.r40.r22_authzed_rebac_tenant_isolation.v1"

_TENANT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}$")
_MAX_CHECKS = 512
_MAX_OUTBOX_EVENTS = 512


@dataclass(frozen=True)
class ReBACCheckSpec:
    """Single Authzed ReBAC authorization check specification."""

    resource: str
    action: str
    subject: str
    resource_tenant_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize check specification to a canonical dictionary."""
        data: dict[str, Any] = {
            "action": self.action,
            "resource": self.resource,
            "subject": self.subject,
        }
        if self.resource_tenant_id is not None:
            data["resource_tenant_id"] = self.resource_tenant_id
        return data


@dataclass(frozen=True)
class OutboxEventSpec:
    """Single transactional outbox replay event specification."""

    event_id: str
    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    attempt: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize outbox event specification to a canonical dictionary."""
        return {
            "attempt": self.attempt,
            "event_id": self.event_id,
            "payload": self.payload,
            "topic": self.topic,
        }


@dataclass(frozen=True)
class ReBACIsolationRequest:
    """Validated ReBAC tenant isolation execution request."""

    schema_version: str
    resource_tenant_id: str
    checks: tuple[ReBACCheckSpec, ...]
    outbox_events: tuple[OutboxEventSpec, ...]

    def to_canonical_dict(self) -> dict[str, Any]:
        """Serialize request to a deterministic dictionary for hashing."""
        return {
            "checks": [item.to_dict() for item in self.checks],
            "outbox_events": [item.to_dict() for item in self.outbox_events],
            "resource_tenant_id": self.resource_tenant_id,
            "schema_version": self.schema_version,
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that a field is a non-empty stripped string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_tenant_id(value: Any, field_name: str) -> str:
    """Validate tenant identifier format."""
    cleaned = _require_non_empty_str(value, field_name)
    if not _TENANT_PATTERN.match(cleaned):
        raise ValueError(f"{field_name} contains invalid characters")
    return cleaned


def _validate_token(value: Any, field_name: str) -> str:
    """Validate resource, action, subject, event, or topic identifier."""
    cleaned = _require_non_empty_str(value, field_name)
    if not _TOKEN_PATTERN.match(cleaned):
        raise ValueError(f"{field_name} contains invalid characters")
    return cleaned


def _parse_check(raw: Any, index: int) -> ReBACCheckSpec:
    """Validate and construct a single ReBACCheckSpec."""
    if not isinstance(raw, dict):
        raise ValueError(f"checks[{index}] must be a dictionary")
    resource = _validate_token(
        raw.get("resource"),
        f"checks[{index}].resource",
    )
    action = _validate_token(
        raw.get("action"),
        f"checks[{index}].action",
    )
    subject = _validate_token(
        raw.get("subject"),
        f"checks[{index}].subject",
    )
    raw_tenant = raw.get("resource_tenant_id")
    resource_tenant_id: str | None = None
    if raw_tenant is not None:
        resource_tenant_id = _validate_tenant_id(
            raw_tenant,
            f"checks[{index}].resource_tenant_id",
        )
    return ReBACCheckSpec(
        resource=resource,
        action=action,
        subject=subject,
        resource_tenant_id=resource_tenant_id,
    )


def _parse_outbox_event(raw: Any, index: int) -> OutboxEventSpec:
    """Validate and construct a single OutboxEventSpec."""
    if not isinstance(raw, dict):
        raise ValueError(f"outbox_events[{index}] must be a dictionary")
    event_id = _validate_token(
        raw.get("event_id"),
        f"outbox_events[{index}].event_id",
    )
    topic = _validate_token(
        raw.get("topic"),
        f"outbox_events[{index}].topic",
    )
    event_payload = raw.get("payload", {})
    if not isinstance(event_payload, dict):
        raise ValueError(
            f"outbox_events[{index}].payload must be a dictionary"
        )
    attempt = raw.get("attempt", 0)
    if isinstance(attempt, bool) or not isinstance(attempt, int):
        raise ValueError(f"outbox_events[{index}].attempt must be an integer")
    if attempt < 0:
        raise ValueError(f"outbox_events[{index}].attempt must be >= 0")
    return OutboxEventSpec(
        event_id=event_id,
        topic=topic,
        payload=dict(event_payload),
        attempt=attempt,
    )


def validate_rebac_isolation_payload(
    payload: dict[str, Any],
) -> ReBACIsolationRequest:
    """Strictly validate an incoming R40-F09 ReBAC isolation payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = _require_non_empty_str(
        payload.get("schema_version"),
        "schema_version",
    )
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version: {schema_version!r}; "
            f"expected {SCHEMA_VERSION!r}"
        )

    resource_tenant_id = _validate_tenant_id(
        payload.get("resource_tenant_id"),
        "resource_tenant_id",
    )

    raw_checks = payload.get("checks")
    if not isinstance(raw_checks, list) or not raw_checks:
        raise ValueError("checks must be a non-empty list")
    if len(raw_checks) > _MAX_CHECKS:
        raise ValueError(f"checks exceeds maximum size of {_MAX_CHECKS}")
    checks = tuple(
        _parse_check(item, idx) for idx, item in enumerate(raw_checks)
    )

    raw_events = payload.get("outbox_events", [])
    if not isinstance(raw_events, list):
        raise ValueError("outbox_events must be a list")
    if len(raw_events) > _MAX_OUTBOX_EVENTS:
        raise ValueError(
            f"outbox_events exceeds maximum size of {_MAX_OUTBOX_EVENTS}"
        )
    outbox_events = tuple(
        _parse_outbox_event(item, idx) for idx, item in enumerate(raw_events)
    )

    return ReBACIsolationRequest(
        schema_version=schema_version,
        resource_tenant_id=resource_tenant_id,
        checks=checks,
        outbox_events=outbox_events,
    )
