"""R40-F15 service: Automated Contract, Load & Regression CI Suite."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from plane.r40_batch1.engine import (
    compute_chained_checksum,
    compute_payload_hash,
)

_DIR = Path(__file__).resolve().parent


def _load_sibling(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, _DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_schema = _load_sibling(
    "automated_contract_load_regression_ci_suite_schema.py",
    "tests_ci_suite_schema",
)
_adapter = _load_sibling(
    "automated_contract_load_regression_ci_suite_adapter.py",
    "tests_ci_suite_adapter",
)

FEATURE_ID = _schema.FEATURE_ID
SCHEMA_VERSION = _schema.SCHEMA_VERSION
EVENT_TYPE = _schema.EVENT_TYPE


def execute_ci_quality_suite(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    degraded_mode: bool = False,
) -> dict[str, Any]:
    req = _schema.validate_ci_quality_suite_payload(payload)
    payload_hash = compute_payload_hash(payload)

    breaking_drifts, additive_drifts = _adapter.evaluate_contract_drifts(
        req.contracts
    )
    idor_passed, idor_violations = _adapter.evaluate_idor_probes(
        req.idor_probes
    )
    sla_runtime_passed, sla_load_passed = _adapter.evaluate_slas(
        observed_runtime_minutes=req.observed_runtime_minutes,
        max_runtime_minutes=req.max_runtime_minutes,
        observed_p95_ms=req.observed_p95_ms,
        target_p95_ms=req.target_p95_ms,
    )
    fixtures_verified = _adapter.verify_fixtures(req.fixtures)

    quality_gate_passed = (
        len(breaking_drifts) == 0
        and idor_passed
        and sla_runtime_passed
        and sla_load_passed
    )

    if degraded_mode:
        # [SES-2] Deterministic hermetic smoke-suite fallback
        audit_checksum = compute_chained_checksum(
            prev_checksum="0" * 64,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            status="DEGRADED_FALLBACK",
            payload_hash=payload_hash,
            step_index=version,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "pipeline_id": req.pipeline_id,
            "quality_gate_passed": quality_gate_passed,
            "breaking_drifts": breaking_drifts,
            "additive_drifts": additive_drifts,
            "idor_passed": idor_passed,
            "idor_violations": idor_violations,
            "sla_runtime_passed": sla_runtime_passed,
            "sla_load_passed": sla_load_passed,
            "fixtures_verified": fixtures_verified,
            "degraded_fallback_used": True,
            "fallback_reason": "ses2_ci_runner_pool_degraded",
            "payload_hash": payload_hash,
            "audit_checksum": audit_checksum,
        }

    status = "COMPLETED" if quality_gate_passed else "FAILED_QUALITY_GATE"
    audit_checksum = compute_chained_checksum(
        prev_checksum="0" * 64,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        status=status,
        payload_hash=payload_hash,
        step_index=version,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "event_type": EVENT_TYPE,
        "pipeline_id": req.pipeline_id,
        "quality_gate_passed": quality_gate_passed,
        "breaking_drifts": breaking_drifts,
        "additive_drifts": additive_drifts,
        "idor_passed": idor_passed,
        "idor_violations": idor_violations,
        "sla_runtime_passed": sla_runtime_passed,
        "sla_load_passed": sla_load_passed,
        "fixtures_verified": fixtures_verified,
        "degraded_fallback_used": False,
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
    }
