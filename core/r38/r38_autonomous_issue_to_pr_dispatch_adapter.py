"""Vector-clock reconciliation and budget gate for R38 dispatch (R40-F03)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Iterable

from .r38_autonomous_issue_to_pr_dispatch_schema import (
    MAX_BUDGET_TOKENS,
    MAX_DELTAS,
    MAX_SESSIONS,
    DeltaOperation,
    DispatchRequest,
    DispatchValidationError,
)

BASE_DISPATCH_TOKENS = 128
BYTES_PER_TOKEN = 4
_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _canonical_json(data: Any) -> str:
    """Serialize data deterministically for SHA-256 hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


class VectorClockReconciler:
    """Deterministic Lamport + vector-clock delta reconciler and compactor."""

    @staticmethod
    def sort_key(delta: DeltaOperation) -> tuple[int, str, str]:
        """Return total-order tie-breaker key (lamport_ts, session, op_id)."""
        return (delta.lamport_ts, delta.session_id, delta.op_id)

    @classmethod
    def reconcile_and_compact(
        cls,
        deltas: Iterable[DeltaOperation],
    ) -> dict[str, Any]:
        """Reconcile deltas into a minimal deterministic compacted snapshot.

        Applies all deltas in strict total order `(lamport_ts, session_id,
        op_id)`, merges element-wise vector clocks, and computes a SHA-256
        snapshot digest over the canonical compacted state and merged clock.
        """
        delta_list = list(deltas)
        if not delta_list:
            raise DispatchValidationError(
                "cannot reconcile an empty delta sequence",
                code="INVALID_DELTAS",
                http_status=400,
            )
        if len(delta_list) > MAX_DELTAS:
            raise DispatchValidationError(
                f"deltas count exceeds maximum of {MAX_DELTAS}",
                code="TOO_MANY_DELTAS",
                http_status=400,
            )

        ordered = sorted(delta_list, key=cls.sort_key)
        merged_clock: dict[str, int] = {}
        raw_state: dict[str, object] = {}
        ordered_op_ids: list[str] = []

        for delta in ordered:
            for session_id, counter in delta.vector_clock.items():
                prev = merged_clock.get(session_id, 0)
                if counter > prev:
                    merged_clock[session_id] = counter
            prev_self = merged_clock.get(delta.session_id, 0)
            if delta.lamport_ts > prev_self:
                merged_clock[delta.session_id] = delta.lamport_ts
            elif delta.session_id not in merged_clock:
                merged_clock[delta.session_id] = delta.lamport_ts

            raw_state[delta.field] = delta.value
            ordered_op_ids.append(delta.op_id)

        if len(merged_clock) > MAX_SESSIONS:
            raise DispatchValidationError(
                f"distinct session count exceeds maximum of {MAX_SESSIONS}",
                code="TOO_MANY_SESSIONS",
                http_status=400,
            )

        vector_clock = {
            key: merged_clock[key] for key in sorted(merged_clock.keys())
        }
        compacted_state = {
            key: raw_state[key] for key in sorted(raw_state.keys())
        }
        digest_payload = {
            "compacted_state": compacted_state,
            "vector_clock": vector_clock,
        }
        snapshot_digest = hashlib.sha256(
            _canonical_json(digest_payload).encode("utf-8")
        ).hexdigest()

        return {
            "compacted_state": compacted_state,
            "vector_clock": vector_clock,
            "snapshot_digest": snapshot_digest,
            "delta_count": len(ordered),
            "ordered_op_ids": tuple(ordered_op_ids),
        }


class DispatchBudgetGate:
    """Enforces per-dispatch token budget and builds deterministic PR plans."""

    @staticmethod
    def estimate_tokens(compacted_state: dict[str, object]) -> int:
        """Deterministically estimate tokens required for a compacted state."""
        encoded = _canonical_json(compacted_state).encode("utf-8")
        state_tokens = math.ceil(len(encoded) / BYTES_PER_TOKEN)
        return BASE_DISPATCH_TOKENS + state_tokens

    @staticmethod
    def build_branch_name(issue_id: str, snapshot_digest: str) -> str:
        """Build a deterministic, git-safe dispatch branch name."""
        slug = _SLUG_RE.sub("-", issue_id.lower()).strip("-")
        if not slug:
            slug = "issue"
        slug = slug[:48].rstrip("-")
        short_digest = snapshot_digest[:12]
        return f"r38/{slug}-{short_digest}"

    @staticmethod
    def build_commit_trailer(issue_id: str) -> str:
        """Build the standardized issue-linking commit trailer."""
        clean_issue = issue_id.lstrip("#")
        return f"Part of #{clean_issue}"

    @classmethod
    def evaluate_and_plan(
        cls,
        request: DispatchRequest,
        snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        """Enforce token budget bounds and produce a deterministic PR plan."""
        budget_tokens = request.budget_tokens
        if budget_tokens <= 0 or budget_tokens > MAX_BUDGET_TOKENS:
            raise DispatchValidationError(
                f"budget_tokens must be between 1 and {MAX_BUDGET_TOKENS}",
                code="INVALID_BUDGET_TOKENS",
                http_status=400,
            )

        compacted_state = snapshot["compacted_state"]
        snapshot_digest = str(snapshot["snapshot_digest"])
        estimated_tokens = cls.estimate_tokens(compacted_state)

        if estimated_tokens > budget_tokens:
            raise DispatchValidationError(
                (
                    f"estimated dispatch tokens ({estimated_tokens}) exceed "
                    f"budget_tokens ({budget_tokens})"
                ),
                code="BUDGET_EXCEEDED",
                http_status=400,
            )

        return {
            "branch_name": cls.build_branch_name(
                request.issue_id,
                snapshot_digest,
            ),
            "commit_trailer": cls.build_commit_trailer(request.issue_id),
            "estimated_tokens": estimated_tokens,
            "compacted_state": compacted_state,
        }
