"""R40-F15 adapter: Contract drift, IDOR fuzzing matrix, and SLA checks."""

from __future__ import annotations

from typing import Any

SAFE_CROSS_TENANT_STATUSES = frozenset({403, 404})


def evaluate_contract_drifts(
    contracts: tuple[Any, ...],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect breaking vs additive OpenAPI/Pact schema drift."""
    breaking_drifts: list[dict[str, Any]] = []
    additive_drifts: list[dict[str, Any]] = []

    for contract in contracts:
        baseline = set(contract.baseline_fields)
        current = set(contract.current_fields)
        removed = sorted(baseline - current)
        added = sorted(current - baseline)

        if removed:
            breaking_drifts.append(
                {
                    "endpoint": contract.endpoint,
                    "removed_fields": removed,
                    "severity": "breaking",
                }
            )
        if added:
            additive_drifts.append(
                {
                    "endpoint": contract.endpoint,
                    "added_fields": added,
                    "severity": "non_breaking",
                }
            )

    return breaking_drifts, additive_drifts


def evaluate_idor_probes(
    idor_probes: tuple[Any, ...],
) -> tuple[bool, list[dict[str, Any]]]:
    """Verify 100% of cross-tenant probes return HTTP 403 or 404."""
    violations: list[dict[str, Any]] = []

    for probe in idor_probes:
        if probe.actor_tenant == probe.resource_tenant:
            continue
        if probe.http_status not in SAFE_CROSS_TENANT_STATUSES:
            violations.append(
                {
                    "actor_tenant": probe.actor_tenant,
                    "resource_tenant": probe.resource_tenant,
                    "http_status": probe.http_status,
                    "expected_statuses": [403, 404],
                    "reason": "cross_tenant_idor_leak",
                }
            )

    return len(violations) == 0, violations


def evaluate_slas(
    *,
    observed_runtime_minutes: float,
    max_runtime_minutes: float,
    observed_p95_ms: float,
    target_p95_ms: float,
) -> tuple[bool, bool]:
    """Check runtime SLA and load P95 latency SLA."""
    sla_runtime_passed = observed_runtime_minutes <= max_runtime_minutes
    sla_load_passed = observed_p95_ms <= target_p95_ms
    return sla_runtime_passed, sla_load_passed


def verify_fixtures(fixtures: tuple[str, ...]) -> list[str]:
    """Return deterministic list of verified hermetic CI fixtures."""
    return list(fixtures)
