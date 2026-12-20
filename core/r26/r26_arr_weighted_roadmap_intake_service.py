"""Stateless service for R26 ARR-Weighted Roadmap Intake (R40-F07)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from core.r26.r26_arr_weighted_roadmap_intake_adapter import (
    ARRWeightedPriorityScorer,
    DownstreamTargetBreaker,
    ExponentialJitterBackoff,
)
from core.r26.r26_arr_weighted_roadmap_intake_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    ARRIntakeValidationError,
    validate_arr_intake_payload,
)

SES2_FALLBACK_REASON = "ses2_circuit_open_or_pool_degraded"
SES2_FALLBACK_MODE = "deterministic_local"


def _sha256_canonical(data: Any) -> str:
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class R26ARRIntakeService:
    """Orchestrates validated ARR-weighted roadmap intake execution."""

    def __init__(
        self,
        *,
        scorer: ARRWeightedPriorityScorer | None = None,
        backoff: ExponentialJitterBackoff | None = None,
        breaker: DownstreamTargetBreaker | None = None,
    ) -> None:
        self._scorer = scorer or ARRWeightedPriorityScorer()
        self._backoff = backoff
        self._breaker = breaker or DownstreamTargetBreaker()

    def execute_arr_intake(
        self,
        tenant_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        version: int = 1,
        degraded_mode: bool = False,
    ) -> dict[str, Any]:
        """Validate, rank, and compute deterministic intake metadata."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ARRIntakeValidationError(
                "tenant_id must be a non-empty string"
            )
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ARRIntakeValidationError(
                "idempotency_key must be a non-empty string"
            )
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version < 1
        ):
            raise ARRIntakeValidationError("version must be an integer >= 1")

        clean_tenant = tenant_id.strip()
        clean_idem = idempotency_key.strip()
        request = validate_arr_intake_payload(payload)

        ranked_items = self._scorer.rank_items(request.items)
        total_arr_usd = round(
            sum(item.arr_usd for item in request.items),
            2,
        )

        backoff = self._backoff or ExponentialJitterBackoff(
            base_delay_ms=request.base_delay_ms
        )
        seed = f"{clean_tenant}:{clean_idem}:{request.intake_id}:{version}"
        retry_schedule_ms = backoff.schedule_ms(
            attempts=request.max_retries,
            seed=seed,
        )

        unique_targets = sorted({item.target for item in request.items})
        if degraded_mode:
            target_status = {
                target: {
                    "target": target,
                    "state": "open",
                    "isolated": True,
                    "failure_count": self._breaker.failure_threshold,
                    "failure_threshold": self._breaker.failure_threshold,
                    "recovery_timeout_s": self._breaker.recovery_timeout_s,
                }
                for target in unique_targets
            }
            degraded_fallback_used = True
        else:
            target_status = {
                target: self._breaker.status(target)
                for target in unique_targets
            }
            degraded_fallback_used = any(
                bool(status.get("isolated"))
                for status in target_status.values()
            )

        payload_hash = _sha256_canonical(payload)
        audit_envelope: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "tenant_id": clean_tenant,
            "idempotency_key": clean_idem,
            "version": version,
            "intake_id": request.intake_id,
            "ranked_items": ranked_items,
            "total_arr_usd": total_arr_usd,
            "retry_schedule_ms": retry_schedule_ms,
            "target_status": target_status,
            "degraded_fallback_used": degraded_fallback_used,
            "payload_hash": payload_hash,
        }
        if degraded_fallback_used:
            audit_envelope["fallback_reason"] = SES2_FALLBACK_REASON
            audit_envelope["fallback_mode"] = SES2_FALLBACK_MODE

        audit_checksum = _sha256_canonical(audit_envelope)

        result: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "intake_id": request.intake_id,
            "tenant_id": clean_tenant,
            "idempotency_key": clean_idem,
            "version": version,
            "ranked_items": ranked_items,
            "total_arr_usd": total_arr_usd,
            "retry_schedule_ms": retry_schedule_ms,
            "target_status": target_status,
            "degraded_fallback_used": degraded_fallback_used,
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
        }
        if degraded_fallback_used:
            result["fallback_reason"] = SES2_FALLBACK_REASON
            result["fallback_mode"] = SES2_FALLBACK_MODE
        return result


def execute_arr_intake(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Stateless module-level entrypoint for R26 ARR-weighted intake."""
    service = R26ARRIntakeService()
    return service.execute_arr_intake(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        payload=payload,
        version=version,
        degraded_mode=degraded_mode,
    )
