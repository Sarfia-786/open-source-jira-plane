"""Adapters for R26 ARR-weighted scoring, backoff, and circuit breaking."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

from core.r26.r26_arr_weighted_roadmap_intake_schema import ARRIntakeItem

_DEFAULT_SEGMENT_WEIGHTS: dict[str, float] = {
    "strategic": 1.6,
    "enterprise": 1.5,
    "mid_market": 1.2,
    "growth": 1.1,
    "smb": 1.0,
    "standard": 1.0,
}


class ARRWeightedPriorityScorer:
    """Computes deterministic ARR-weighted priority scores across segments."""

    def __init__(
        self,
        segment_weights: Mapping[str, float] | None = None,
    ) -> None:
        self._segment_weights: dict[str, float] = dict(
            _DEFAULT_SEGMENT_WEIGHTS
        )
        if segment_weights is not None:
            for key, weight in segment_weights.items():
                self._segment_weights[key.strip().lower()] = float(weight)

    def score_item(self, item: ARRIntakeItem) -> float:
        """Return deterministic ARR-weighted priority score for one item."""
        segment_weight = self._segment_weights.get(item.segment.lower(), 1.0)
        account_factor = 1.0 + 0.1 * max(0, item.account_count - 1)
        raw_score = (
            (item.arr_usd / 1000.0)
            * (item.urgency / item.effort)
            * segment_weight
            * account_factor
        )
        return round(raw_score, 4)

    def rank_items(
        self,
        items: Sequence[ARRIntakeItem],
    ) -> list[dict[str, Any]]:
        """Score and rank items deterministically by priority score."""
        scored = [(self.score_item(item), item) for item in items]
        scored.sort(
            key=lambda pair: (-pair[0], -pair[1].arr_usd, pair[1].item_id)
        )
        ranked: list[dict[str, Any]] = []
        for rank_idx, (priority_score, item) in enumerate(scored, start=1):
            entry: dict[str, Any] = {
                "rank": rank_idx,
                "item_id": item.item_id,
                "title": item.title,
                "arr_usd": item.arr_usd,
                "urgency": item.urgency,
                "effort": item.effort,
                "segment": item.segment,
                "account_count": item.account_count,
                "target": item.target,
                "priority_score": priority_score,
            }
            if item.target_url is not None:
                entry["target_url"] = item.target_url
            if item.account_id is not None:
                entry["account_id"] = item.account_id
            ranked.append(entry)
        return ranked


class ExponentialJitterBackoff:
    """Deterministic SHA-256-seeded exponential jitter backoff calculator."""

    def __init__(
        self,
        *,
        base_delay_ms: int = 250,
        max_delay_ms: int = 30000,
        jitter_ratio: float = 0.25,
    ) -> None:
        if base_delay_ms <= 0:
            raise ValueError("base_delay_ms must be > 0")
        if max_delay_ms < base_delay_ms:
            raise ValueError("max_delay_ms must be >= base_delay_ms")
        if not 0.0 <= jitter_ratio <= 1.0:
            raise ValueError("jitter_ratio must be in [0.0, 1.0]")
        self.base_delay_ms = base_delay_ms
        self.max_delay_ms = max_delay_ms
        self.jitter_ratio = jitter_ratio

    def delay_ms(self, attempt: int, seed: str) -> int:
        """Compute deterministic jittered backoff delay in ms for attempt."""
        if attempt < 0:
            raise ValueError("attempt must be >= 0")
        exp_delay = min(
            self.max_delay_ms,
            self.base_delay_ms * (1 << attempt),
        )
        digest = hashlib.sha256(f"{seed}:{attempt}".encode("utf-8")).digest()
        unit_interval = int.from_bytes(digest[:8], "big") / float(
            (1 << 64) - 1
        )
        jitter = int(round(exp_delay * self.jitter_ratio * unit_interval))
        return min(self.max_delay_ms, exp_delay + jitter)

    def schedule_ms(self, attempts: int, seed: str) -> list[int]:
        """Return deterministic delay schedule in ms across attempts."""
        if attempts < 0:
            raise ValueError("attempts must be >= 0")
        return [
            self.delay_ms(attempt=idx, seed=seed) for idx in range(attempts)
        ]


@dataclass
class _TargetCircuitState:
    failure_count: int = 0
    opened_at: float | None = None


class DownstreamTargetBreaker:
    """Isolates degraded downstream targets after 5 failures for 30s."""

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        recovery_timeout_s: float = 30.0,
        now_fn: Callable[[], float] | None = None,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if recovery_timeout_s <= 0.0:
            raise ValueError("recovery_timeout_s must be > 0")
        self.failure_threshold = failure_threshold
        self.recovery_timeout_s = recovery_timeout_s
        self._now_fn = now_fn or time.monotonic
        self._targets: dict[str, _TargetCircuitState] = {}

    def _state_name(self, state: _TargetCircuitState) -> str:
        if state.opened_at is None:
            return "closed"
        elapsed = self._now_fn() - state.opened_at
        if elapsed < self.recovery_timeout_s:
            return "open"
        return "half_open"

    def is_open(self, target: str) -> bool:
        """Return True if the downstream target is currently isolated."""
        state = self._targets.get(target)
        if state is None:
            return False
        return self._state_name(state) == "open"

    def can_execute(self, target: str) -> bool:
        """Return True if requests to target are currently allowed."""
        return not self.is_open(target)

    def record_failure(self, target: str) -> str:
        """Record a failure for target and return its resulting state."""
        state = self._targets.setdefault(target, _TargetCircuitState())
        state.failure_count += 1
        if state.failure_count >= self.failure_threshold:
            state.opened_at = self._now_fn()
        return self._state_name(state)

    def record_success(self, target: str) -> str:
        """Reset failure tracking for target and return closed state."""
        self._targets[target] = _TargetCircuitState()
        return "closed"

    def status(self, target: str) -> dict[str, Any]:
        """Return structured health status for a downstream target."""
        state = self._targets.get(target, _TargetCircuitState())
        state_name = self._state_name(state)
        return {
            "target": target,
            "state": state_name,
            "isolated": state_name == "open",
            "failure_count": state.failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout_s": self.recovery_timeout_s,
        }
