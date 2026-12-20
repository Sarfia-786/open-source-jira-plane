"""R40-F15 schema: Automated Contract, Load & Regression CI Suite."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F15"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.automated_contract_load_regression_ci_suite.v1"

DEFAULT_MAX_RUNTIME_MINUTES = 8.0
DEFAULT_TARGET_P95_MS = 150.0
DEFAULT_OBSERVED_P95_MS = 42.0
DEFAULT_OBSERVED_RUNTIME_MINUTES = 4.5


@dataclass(frozen=True)
class ContractSpec:
    endpoint: str
    baseline_fields: tuple[str, ...]
    current_fields: tuple[str, ...]


@dataclass(frozen=True)
class IDORProbe:
    actor_tenant: str
    resource_tenant: str
    http_status: int


@dataclass(frozen=True)
class CIQualitySuiteRequest:
    schema_version: str
    pipeline_id: str
    max_runtime_minutes: float
    target_p95_ms: float
    observed_p95_ms: float
    observed_runtime_minutes: float
    contracts: tuple[ContractSpec, ...]
    idor_probes: tuple[IDORProbe, ...]
    fixtures: tuple[str, ...]


def _parse_float(raw: Any, field_name: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{field_name} must be a finite number.")
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")
    return value


def _parse_str_list(raw: Any, field_name: str) -> tuple[str, ...]:
    if not isinstance(raw, list):
        raise ValueError(f"{field_name} must be a list of strings.")
    result: list[str] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"{field_name}[{idx}] must be a non-empty string."
            )
        cleaned = item.strip()
        if cleaned not in result:
            result.append(cleaned)
    return tuple(result)


def validate_ci_quality_suite_payload(
    payload: dict[str, Any],
) -> CIQualitySuiteRequest:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")

    schema_version = str(payload.get("schema_version", "")).strip()
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be '{SCHEMA_VERSION}', "
            f"got '{schema_version}'."
        )

    pipeline_id = str(payload.get("pipeline_id", "")).strip()
    if not pipeline_id or len(pipeline_id) > 128:
        raise ValueError(
            "pipeline_id must be a non-empty string (<= 128 chars)."
        )

    max_runtime_minutes = _parse_float(
        payload.get("max_runtime_minutes", DEFAULT_MAX_RUNTIME_MINUTES),
        "max_runtime_minutes",
    )
    if max_runtime_minutes <= 0.0 or max_runtime_minutes > 60.0:
        raise ValueError("max_runtime_minutes must be in (0.0, 60.0].")

    target_p95_ms = _parse_float(
        payload.get("target_p95_ms", DEFAULT_TARGET_P95_MS),
        "target_p95_ms",
    )
    if target_p95_ms <= 0.0:
        raise ValueError("target_p95_ms must be > 0.")

    observed_p95_ms = _parse_float(
        payload.get("observed_p95_ms", DEFAULT_OBSERVED_P95_MS),
        "observed_p95_ms",
    )
    if observed_p95_ms < 0.0:
        raise ValueError("observed_p95_ms must be >= 0.")

    observed_runtime_minutes = _parse_float(
        payload.get(
            "observed_runtime_minutes", DEFAULT_OBSERVED_RUNTIME_MINUTES
        ),
        "observed_runtime_minutes",
    )
    if observed_runtime_minutes < 0.0:
        raise ValueError("observed_runtime_minutes must be >= 0.")

    raw_contracts = payload.get("contracts", [])
    if not isinstance(raw_contracts, list):
        raise ValueError("contracts must be a list.")
    parsed_contracts: list[ContractSpec] = []
    for idx, item in enumerate(raw_contracts):
        if not isinstance(item, dict):
            raise ValueError(f"contracts[{idx}] must be an object.")
        endpoint = str(item.get("endpoint", "")).strip()
        if not endpoint:
            raise ValueError(f"contracts[{idx}].endpoint is required.")
        baseline_fields = _parse_str_list(
            item.get("baseline_fields", []),
            f"contracts[{idx}].baseline_fields",
        )
        current_fields = _parse_str_list(
            item.get("current_fields", []),
            f"contracts[{idx}].current_fields",
        )
        parsed_contracts.append(
            ContractSpec(
                endpoint=endpoint,
                baseline_fields=baseline_fields,
                current_fields=current_fields,
            )
        )

    raw_probes = payload.get("idor_probes", [])
    if not isinstance(raw_probes, list):
        raise ValueError("idor_probes must be a list.")
    parsed_probes: list[IDORProbe] = []
    for idx, probe in enumerate(raw_probes):
        if not isinstance(probe, dict):
            raise ValueError(f"idor_probes[{idx}] must be an object.")
        actor_tenant = str(probe.get("actor_tenant", "")).strip()
        if not actor_tenant:
            raise ValueError(f"idor_probes[{idx}].actor_tenant is required.")
        resource_tenant = str(probe.get("resource_tenant", "")).strip()
        if not resource_tenant:
            raise ValueError(
                f"idor_probes[{idx}].resource_tenant is required."
            )
        raw_status = probe.get("http_status")
        if isinstance(raw_status, bool) or not isinstance(raw_status, int):
            raise ValueError(
                f"idor_probes[{idx}].http_status must be an integer."
            )
        if raw_status < 100 or raw_status > 599:
            raise ValueError(
                f"idor_probes[{idx}].http_status must be in 100..599."
            )
        parsed_probes.append(
            IDORProbe(
                actor_tenant=actor_tenant,
                resource_tenant=resource_tenant,
                http_status=raw_status,
            )
        )

    raw_fixtures = payload.get("fixtures")
    if raw_fixtures is None:
        fixtures: tuple[str, ...] = ()
    else:
        fixtures = _parse_str_list(raw_fixtures, "fixtures")

    return CIQualitySuiteRequest(
        schema_version=schema_version,
        pipeline_id=pipeline_id,
        max_runtime_minutes=max_runtime_minutes,
        target_p95_ms=target_p95_ms,
        observed_p95_ms=observed_p95_ms,
        observed_runtime_minutes=observed_runtime_minutes,
        contracts=tuple(parsed_contracts),
        idor_probes=tuple(parsed_probes),
        fixtures=fixtures,
    )
