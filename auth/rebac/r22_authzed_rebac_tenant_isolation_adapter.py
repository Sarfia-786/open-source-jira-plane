"""Adapters for R40-F09 tenant isolation verification and outbox planning."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

from auth.rebac.r22_authzed_rebac_tenant_isolation_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    ReBACIsolationRequest,
)

_TENANT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_EMBEDDED_TENANT_PREFIX = re.compile(
    r"^(?:tenant[:/])([A-Za-z0-9][A-Za-z0-9._-]{0,127})(?:[:/].*)?$"
)


def _sha256_canonical(data: Any) -> str:
    """Compute a 64-char SHA-256 hex digest over canonical JSON."""
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class IsolationVerificationResult:
    """Outcome of fail-closed tenant boundary verification."""

    isolation_verified: bool
    violations: list[dict[str, Any]]
    checked_count: int
    circuit_state: str


class TenantIsolationVerifier:
    """Fail-closed tenant boundary verifier for Authzed ReBAC checks."""

    def verify(
        self,
        *,
        authenticated_tenant_id: str,
        request: ReBACIsolationRequest,
    ) -> IsolationVerificationResult:
        """Verify all requested checks remain strictly inside tenant bounds."""
        violations: list[dict[str, Any]] = []

        if (
            not isinstance(authenticated_tenant_id, str)
            or not authenticated_tenant_id.strip()
            or not _TENANT_ID_PATTERN.match(authenticated_tenant_id.strip())
        ):
            violations.append(
                {
                    "code": "invalid_authenticated_tenant",
                    "detail": "Authenticated tenant context is missing",
                    "resource": "*",
                }
            )
            return IsolationVerificationResult(
                isolation_verified=False,
                violations=violations,
                checked_count=0,
                circuit_state="open",
            )

        tenant = authenticated_tenant_id.strip()

        if request.resource_tenant_id != tenant:
            violations.append(
                {
                    "code": "cross_tenant_boundary_violation",
                    "detail": (
                        "Payload resource_tenant_id does not match "
                        "authenticated tenant_id"
                    ),
                    "expected_tenant": tenant,
                    "observed_tenant": request.resource_tenant_id,
                    "resource": "*",
                }
            )

        for idx, check in enumerate(request.checks):
            if (
                check.resource_tenant_id is not None
                and check.resource_tenant_id != tenant
            ):
                violations.append(
                    {
                        "check_index": idx,
                        "code": "cross_tenant_resource_leak",
                        "detail": (
                            "Check resource_tenant_id crosses tenant boundary"
                        ),
                        "expected_tenant": tenant,
                        "observed_tenant": check.resource_tenant_id,
                        "resource": check.resource,
                    }
                )

            if ".." in check.resource or ".." in check.subject:
                violations.append(
                    {
                        "check_index": idx,
                        "code": "unsafe_traversal_reference",
                        "detail": "Path traversal segment is not permitted",
                        "resource": check.resource,
                    }
                )

            embedded_res = self._extract_embedded_tenant(check.resource)
            if embedded_res is not None and embedded_res != tenant:
                violations.append(
                    {
                        "check_index": idx,
                        "code": "cross_tenant_resource_prefix",
                        "detail": (
                            "Resource identifier embeds a foreign tenant"
                        ),
                        "expected_tenant": tenant,
                        "observed_tenant": embedded_res,
                        "resource": check.resource,
                    }
                )

            embedded_sub = self._extract_embedded_tenant(check.subject)
            if embedded_sub is not None and embedded_sub != tenant:
                violations.append(
                    {
                        "check_index": idx,
                        "code": "cross_tenant_subject_prefix",
                        "detail": (
                            "Subject identifier embeds a foreign tenant"
                        ),
                        "expected_tenant": tenant,
                        "observed_tenant": embedded_sub,
                        "resource": check.resource,
                        "subject": check.subject,
                    }
                )

        isolation_verified = len(violations) == 0
        circuit_state = "closed" if isolation_verified else "open"
        return IsolationVerificationResult(
            isolation_verified=isolation_verified,
            violations=violations,
            checked_count=len(request.checks),
            circuit_state=circuit_state,
        )

    @staticmethod
    def _extract_embedded_tenant(identifier: str) -> str | None:
        """Extract an explicit tenant prefix from an identifier if present."""
        match = _EMBEDDED_TENANT_PREFIX.match(identifier)
        if match:
            return match.group(1)
        return None


class TransactionalOutboxPlanner:
    """Builds idempotent outbox replay entries with SHA-256 digests."""

    def __init__(
        self,
        *,
        base_backoff_ms: int = 250,
        max_backoff_ms: int = 30000,
        max_attempts: int = 5,
    ) -> None:
        if base_backoff_ms <= 0:
            raise ValueError("base_backoff_ms must be > 0")
        if max_backoff_ms < base_backoff_ms:
            raise ValueError("max_backoff_ms must be >= base_backoff_ms")
        if max_attempts <= 0:
            raise ValueError("max_attempts must be > 0")
        self._base_backoff_ms = base_backoff_ms
        self._max_backoff_ms = max_backoff_ms
        self._max_attempts = max_attempts

    def plan(
        self,
        *,
        tenant_id: str,
        idempotency_key: str,
        request: ReBACIsolationRequest,
        isolation_verified: bool,
        version: int = 1,
    ) -> list[dict[str, Any]]:
        """Plan idempotent outbox entries; fail closed when unverified."""
        if not isolation_verified:
            return []

        entries: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()

        for event in request.outbox_events:
            dedupe_key = (event.event_id, event.topic)
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)

            replay_key = _sha256_canonical(
                {
                    "event_id": event.event_id,
                    "idempotency_key": idempotency_key,
                    "tenant_id": tenant_id,
                    "topic": event.topic,
                    "version": version,
                }
            )
            integrity_digest = _sha256_canonical(
                {
                    "event_id": event.event_id,
                    "event_type": EVENT_TYPE,
                    "feature_id": FEATURE_ID,
                    "payload": event.payload,
                    "schema_version": SCHEMA_VERSION,
                    "tenant_id": tenant_id,
                    "topic": event.topic,
                }
            )
            backoff = self._compute_backoff(
                attempt=event.attempt,
                digest_hex=integrity_digest,
            )
            entries.append(
                {
                    "backoff": backoff,
                    "event_id": event.event_id,
                    "idempotency_key": replay_key,
                    "integrity_digest": integrity_digest,
                    "status": "pending_replay",
                    "tenant_id": tenant_id,
                    "topic": event.topic,
                }
            )

        return entries

    def _compute_backoff(
        self,
        *,
        attempt: int,
        digest_hex: str,
    ) -> dict[str, Any]:
        """Compute deterministic adaptive exponential backoff metadata."""
        exponent = min(max(attempt, 0), 10)
        raw_delay = self._base_backoff_ms * (2**exponent)
        capped_delay = min(self._max_backoff_ms, raw_delay)
        jitter_ceiling = max(1, capped_delay // 4)
        jitter_seed = int(digest_hex[:8], 16)
        jitter_ms = jitter_seed % jitter_ceiling
        next_delay_ms = min(self._max_backoff_ms, capped_delay + jitter_ms)
        return {
            "attempt": attempt,
            "base_ms": self._base_backoff_ms,
            "jitter_ms": jitter_ms,
            "max_attempts": self._max_attempts,
            "max_ms": self._max_backoff_ms,
            "next_delay_ms": next_delay_ms,
            "strategy": "adaptive_exponential",
        }
