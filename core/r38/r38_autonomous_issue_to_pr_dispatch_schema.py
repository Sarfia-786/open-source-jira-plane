"""Schema and validation for R38 Autonomous Issue-to-PR Dispatch (R40-F03)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.r38_autonomous_issue_to_pr_dispatch.v1"
ENDPOINT_PATH = (
    "/api/v2/open_source_jira_plane/r38-autonomous-issue-to-pr-dispatch"
)
ENTITY_TABLE = "open_source_jira_plane_core_f03_state_f03"
FEATURE_ID = "R40-F03"

MAX_DELTAS = 512
MAX_SESSIONS = 100
DEFAULT_BUDGET_TOKENS = 10000
MAX_BUDGET_TOKENS = 500000
MAX_ISSUE_ID_LEN = 128
MAX_BRANCH_LEN = 255

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
_ISSUE_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class DispatchValidationError(ValueError):
    """Raised when an R38 dispatch request fails schema validation."""

    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        http_status: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


@dataclass(frozen=True)
class DeltaOperation:
    """Single CRDT-style state delta tagged with Lamport & vector clocks."""

    op_id: str
    session_id: str
    lamport_ts: int
    vector_clock: dict[str, int]
    field: str
    value: object


@dataclass(frozen=True)
class DispatchRequest:
    """Validated payload for an R38 autonomous issue-to-PR dispatch."""

    schema_version: str
    issue_id: str
    repository: str
    target_branch: str
    deltas: tuple[DeltaOperation, ...]
    budget_tokens: int = DEFAULT_BUDGET_TOKENS


def _is_strict_int(value: Any) -> bool:
    """Return True if value is an int and not a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_non_empty_str(
    value: Any,
    field_name: str,
    code: str,
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DispatchValidationError(
            f"{field_name} must be a non-empty string",
            code=code,
            http_status=400,
        )
    return value.strip()


def _validate_repository(value: Any) -> str:
    repo = _validate_non_empty_str(
        value,
        "repository",
        "INVALID_REPOSITORY",
    )
    if not _REPO_RE.fullmatch(repo):
        raise DispatchValidationError(
            "repository must match owner/name with safe characters",
            code="INVALID_REPOSITORY",
            http_status=400,
        )
    owner, name = repo.split("/", 1)
    if (
        owner in {".", ".."}
        or name in {".", ".."}
        or ".." in owner
        or ".." in name
    ):
        raise DispatchValidationError(
            "repository segments must not contain path traversal",
            code="INVALID_REPOSITORY",
            http_status=400,
        )
    return repo


def _validate_target_branch(value: Any) -> str:
    branch = _validate_non_empty_str(
        value,
        "target_branch",
        "INVALID_TARGET_BRANCH",
    )
    if (
        len(branch) > MAX_BRANCH_LEN
        or not _BRANCH_RE.fullmatch(branch)
        or ".." in branch
        or "//" in branch
        or branch.startswith(("/", ".", "-"))
        or branch.endswith(("/", ".", ".lock"))
    ):
        raise DispatchValidationError(
            "target_branch contains unsafe or disallowed characters",
            code="INVALID_TARGET_BRANCH",
            http_status=400,
        )
    return branch


def _validate_issue_id(value: Any) -> str:
    issue_id = _validate_non_empty_str(
        value,
        "issue_id",
        "INVALID_ISSUE_ID",
    )
    if (
        len(issue_id) > MAX_ISSUE_ID_LEN
        or not _ISSUE_ID_RE.fullmatch(issue_id)
        or ".." in issue_id
    ):
        raise DispatchValidationError(
            "issue_id must contain only safe identifier characters",
            code="INVALID_ISSUE_ID",
            http_status=400,
        )
    return issue_id


def _validate_vector_clock(raw_clock: Any) -> dict[str, int]:
    if not isinstance(raw_clock, dict):
        raise DispatchValidationError(
            "delta vector_clock must be a mapping",
            code="INVALID_VECTOR_CLOCK",
            http_status=400,
        )
    clock: dict[str, int] = {}
    for session_key, counter in raw_clock.items():
        clean_key = _validate_non_empty_str(
            session_key,
            "vector_clock key",
            "INVALID_VECTOR_CLOCK",
        )
        if not _is_strict_int(counter) or counter < 0:
            raise DispatchValidationError(
                "vector_clock counters must be non-negative integers",
                code="INVALID_VECTOR_CLOCK",
                http_status=400,
            )
        clock[clean_key] = counter
    return clock


def _validate_delta(raw_delta: Any) -> DeltaOperation:
    if isinstance(raw_delta, DeltaOperation):
        raw_map: dict[str, Any] = {
            "op_id": raw_delta.op_id,
            "session_id": raw_delta.session_id,
            "lamport_ts": raw_delta.lamport_ts,
            "vector_clock": raw_delta.vector_clock,
            "field": raw_delta.field,
            "value": raw_delta.value,
        }
    elif isinstance(raw_delta, dict):
        raw_map = raw_delta
    else:
        raise DispatchValidationError(
            "each delta must be an object",
            code="INVALID_DELTA",
            http_status=400,
        )

    op_id = _validate_non_empty_str(
        raw_map.get("op_id"),
        "delta.op_id",
        "INVALID_DELTA",
    )
    session_id = _validate_non_empty_str(
        raw_map.get("session_id"),
        "delta.session_id",
        "INVALID_DELTA",
    )
    lamport_ts = raw_map.get("lamport_ts")
    if not _is_strict_int(lamport_ts) or lamport_ts < 0:
        raise DispatchValidationError(
            "delta.lamport_ts must be a non-negative integer",
            code="INVALID_DELTA",
            http_status=400,
        )
    vector_clock = _validate_vector_clock(raw_map.get("vector_clock", {}))
    field = _validate_non_empty_str(
        raw_map.get("field"),
        "delta.field",
        "INVALID_DELTA",
    )
    if "value" not in raw_map:
        raise DispatchValidationError(
            "delta.value is required",
            code="INVALID_DELTA",
            http_status=400,
        )
    value = raw_map["value"]
    try:
        json.dumps(value, sort_keys=True)
    except (TypeError, ValueError) as exc:
        raise DispatchValidationError(
            "delta.value must be JSON-serializable",
            code="INVALID_DELTA",
            http_status=400,
        ) from exc

    return DeltaOperation(
        op_id=op_id,
        session_id=session_id,
        lamport_ts=lamport_ts,
        vector_clock=vector_clock,
        field=field,
        value=value,
    )


def validate_dispatch_payload(payload: dict[str, Any]) -> DispatchRequest:
    """Validate and parse a raw R38 issue-to-PR dispatch payload."""
    if not isinstance(payload, dict):
        raise DispatchValidationError(
            "payload must be a JSON object",
            code="INVALID_PAYLOAD",
            http_status=400,
        )

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise DispatchValidationError(
            f"schema_version must equal '{SCHEMA_VERSION}'",
            code="INVALID_SCHEMA_VERSION",
            http_status=400,
        )

    issue_id = _validate_issue_id(payload.get("issue_id"))
    repository = _validate_repository(payload.get("repository"))
    target_branch = _validate_target_branch(payload.get("target_branch"))

    budget_tokens = payload.get("budget_tokens", DEFAULT_BUDGET_TOKENS)
    if (
        not _is_strict_int(budget_tokens)
        or budget_tokens <= 0
        or budget_tokens > MAX_BUDGET_TOKENS
    ):
        raise DispatchValidationError(
            f"budget_tokens must be between 1 and {MAX_BUDGET_TOKENS}",
            code="INVALID_BUDGET_TOKENS",
            http_status=400,
        )

    raw_deltas = payload.get("deltas")
    if not isinstance(raw_deltas, (list, tuple)) or len(raw_deltas) == 0:
        raise DispatchValidationError(
            "deltas must be a non-empty list",
            code="INVALID_DELTAS",
            http_status=400,
        )
    if len(raw_deltas) > MAX_DELTAS:
        raise DispatchValidationError(
            f"deltas count exceeds maximum of {MAX_DELTAS}",
            code="TOO_MANY_DELTAS",
            http_status=400,
        )

    deltas: list[DeltaOperation] = []
    sessions: set[str] = set()
    for raw_delta in raw_deltas:
        delta = _validate_delta(raw_delta)
        deltas.append(delta)
        sessions.add(delta.session_id)
        sessions.update(delta.vector_clock.keys())

    if len(sessions) > MAX_SESSIONS:
        raise DispatchValidationError(
            f"distinct session count exceeds maximum of {MAX_SESSIONS}",
            code="TOO_MANY_SESSIONS",
            http_status=400,
        )

    return DispatchRequest(
        schema_version=schema_version,
        issue_id=issue_id,
        repository=repository,
        target_branch=target_branch,
        deltas=tuple(deltas),
        budget_tokens=budget_tokens,
    )
