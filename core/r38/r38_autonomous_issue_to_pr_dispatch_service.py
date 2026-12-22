"""Service layer for R38 Autonomous Issue-to-PR Dispatch (R40-F03)."""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from .r38_autonomous_issue_to_pr_dispatch_adapter import (
    DispatchBudgetGate,
    VectorClockReconciler,
)
from .r38_autonomous_issue_to_pr_dispatch_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    DispatchValidationError,
    validate_dispatch_payload,
)

_GENESIS_CHECKSUM = "0" * 64


def _sha256_canonical(data: Any) -> str:
    """Compute a deterministic SHA-256 hex digest over canonical JSON."""
    serialized = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class IssueToPRDispatchService:
    """Orchestrates validated, idempotent, audit-chained issue-to-PR runs."""

    def __init__(self) -> None:
        self._last_checksum_by_tenant: dict[str, str] = {}
        self._idempotency_store: dict[
            tuple[str, str],
            tuple[str, dict[str, Any]],
        ] = {}

    def execute_dispatch(
        self,
        tenant_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        version: int = 1,
    ) -> dict[str, Any]:
        """Validate, reconcile, budget-gate, and audit-chain a dispatch."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise DispatchValidationError(
                "tenant_id must be a non-empty string",
                code="INVALID_TENANT_ID",
                http_status=400,
            )
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise DispatchValidationError(
                "idempotency_key must be a non-empty string",
                code="INVALID_IDEMPOTENCY_KEY",
                http_status=400,
            )
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or version <= 0
        ):
            raise DispatchValidationError(
                "version must be a positive integer",
                code="INVALID_VERSION",
                http_status=400,
            )

        clean_tenant = tenant_id.strip()
        clean_idem_key = idempotency_key.strip()

        request = validate_dispatch_payload(payload)
        payload_hash = _sha256_canonical(payload)

        cache_key = (clean_tenant, clean_idem_key)
        cached = self._idempotency_store.get(cache_key)
        if cached is not None:
            cached_hash, cached_result = cached
            if cached_hash != payload_hash:
                raise DispatchValidationError(
                    "idempotency_key reused with a different payload",
                    code="IDEMPOTENCY_CONFLICT",
                    http_status=400,
                )
            return copy.deepcopy(cached_result)

        snapshot = VectorClockReconciler.reconcile_and_compact(request.deltas)
        dispatch_plan = DispatchBudgetGate.evaluate_and_plan(request, snapshot)

        prev_checksum = self._last_checksum_by_tenant.get(
            clean_tenant,
            _GENESIS_CHECKSUM,
        )
        audit_material = {
            "prev_checksum": prev_checksum,
            "tenant_id": clean_tenant,
            "idempotency_key": clean_idem_key,
            "version": version,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "issue_id": request.issue_id,
            "repository": request.repository,
            "target_branch": request.target_branch,
            "dispatch_branch": dispatch_plan["branch_name"],
            "snapshot_digest": snapshot["snapshot_digest"],
            "payload_hash": payload_hash,
        }
        audit_checksum = _sha256_canonical(audit_material)
        self._last_checksum_by_tenant[clean_tenant] = audit_checksum

        result: dict[str, Any] = {
            "schema_version": request.schema_version,
            "feature_id": FEATURE_ID,
            "issue_id": request.issue_id,
            "repository": request.repository,
            "target_branch": request.target_branch,
            "dispatch_branch": dispatch_plan["branch_name"],
            "commit_trailer": dispatch_plan["commit_trailer"],
            "estimated_tokens": dispatch_plan["estimated_tokens"],
            "vector_clock": snapshot["vector_clock"],
            "compacted_state": snapshot["compacted_state"],
            "delta_count": snapshot["delta_count"],
            "snapshot_digest": snapshot["snapshot_digest"],
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
            "event_type": EVENT_TYPE,
        }
        self._idempotency_store[cache_key] = (
            payload_hash,
            copy.deepcopy(result),
        )
        return result


def execute_dispatch(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Stateless module-level entrypoint delegating to IssueToPRDispatchService."""
    service = IssueToPRDispatchService()
    return service.execute_dispatch(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
    )
