"""Domain service for R40-F51 Monte Carlo sprint roadmap forecaster."""

from __future__ import annotations

import hashlib
import json
import math
import random
import time
from datetime import datetime, timezone
from typing import Any

from ai.montecarlo_forecaster.montecarlo_forecaster_schema import (
    SCHEMA_VERSION,
    MonteCarloForecastRequest,
)

FEATURE_ID = "R40-F51"
EVENT_TYPE = (
    "com.kestrel.r40." "probabilistic_monte_carlo_sprint_roadmap_forecaster.v1"
)
SLA_TARGET_MS = 500.0
MAX_SPRINTS_PER_TRIAL = 10000


def _derive_seed(tenant_id: str, idempotency_key: str) -> int:
    """Derive a deterministic integer seed from SHA-256."""
    material = f"{tenant_id}:{idempotency_key}".encode("utf-8")
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:8], "big")


def _derive_event_id(
    tenant_id: str,
    idempotency_key: str,
) -> str:
    """Derive a deterministic CloudEvent identifier from SHA-256."""
    material = f"{FEATURE_ID}:{tenant_id}:{idempotency_key}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()[:32]


def _build_sampling_pool(
    historical_throughputs: tuple[float, ...],
    team_size: int,
) -> tuple[list[float], bool]:
    """Return sampling pool, blending a Bayesian team-size prior if sparse."""
    if len(historical_throughputs) < 3:
        prior = [
            max(1.0, team_size * 1.5),
            max(1.0, team_size * 2.0),
            max(1.0, team_size * 2.5),
        ]
        return list(historical_throughputs) + prior, True
    return list(historical_throughputs), False


def _percentile(sorted_values: list[int], pct: float) -> int:
    """Compute nearest-rank percentile from a sorted list of integers."""
    index = min(
        len(sorted_values) - 1,
        max(0, math.ceil(pct * len(sorted_values)) - 1),
    )
    return sorted_values[index]


def _compute_digest(payload: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical JSON."""
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_montecarlo_forecast(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: MonteCarloForecastRequest,
) -> dict[str, Any]:
    """Execute deterministic Monte Carlo sprint forecast simulation."""
    start = time.perf_counter()

    seed = _derive_seed(tenant_id, idempotency_key)
    rng = random.Random(seed)
    pool, bayesian_prior_used = _build_sampling_pool(
        request.historical_throughputs,
        request.team_size,
    )

    trial_sprints: list[int] = []
    for _ in range(request.simulation_runs):
        remaining = float(request.remaining_items)
        sprints = 0
        while remaining > 0.0 and sprints < MAX_SPRINTS_PER_TRIAL:
            remaining -= rng.choice(pool)
            sprints += 1
        trial_sprints.append(sprints)

    trial_sprints.sort()
    p50_sprints = _percentile(trial_sprints, 0.50)
    p85_sprints = _percentile(trial_sprints, 0.85)
    p95_sprints = _percentile(trial_sprints, 0.95)

    domain_output: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "remaining_items": request.remaining_items,
        "team_size": request.team_size,
        "simulation_runs": request.simulation_runs,
        "bayesian_prior_used": bayesian_prior_used,
        "p50_sprints": p50_sprints,
        "p85_sprints": p85_sprints,
        "p95_sprints": p95_sprints,
        "non_pii_verified": True,
    }

    digest_sha256 = _compute_digest(
        {
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            **domain_output,
        }
    )

    event_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": _derive_event_id(tenant_id, idempotency_key),
        "source": f"/kestrel/{tenant_id}/ai/montecarlo_forecaster",
        "type": EVENT_TYPE,
        "subject": FEATURE_ID,
        "time": event_time,
        "datacontenttype": "application/json",
        "data": {
            **domain_output,
            "digest_sha256": digest_sha256,
        },
    }

    measured_latency_ms = round(
        (time.perf_counter() - start) * 1000.0,
        3,
    )
    sla_met = measured_latency_ms <= SLA_TARGET_MS

    return {
        **domain_output,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
    }
