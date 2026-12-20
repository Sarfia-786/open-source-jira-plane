"""Schema definitions and validation for R40-F43 swarm dispatcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_ALLOWED_BRANCH_PREFIXES: tuple[str, ...] = ("feat/", "fix/", "r11/")


def _require_non_empty_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value.strip()


def _require_str_list(
    data: dict[str, Any],
    key: str,
    *,
    default: list[str] | None = None,
    allow_empty: bool = True,
) -> list[str]:
    if key not in data or data[key] is None:
        if default is not None:
            return list(default)
        raise ValueError(f"{key} must be a list of strings")
    raw = data[key]
    if not isinstance(raw, list):
        raise ValueError(f"{key} must be a list of strings")
    cleaned: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{key} entries must be non-empty strings")
        cleaned.append(item.strip())
    if not allow_empty and not cleaned:
        raise ValueError(f"{key} must not be empty")
    return cleaned


def _require_int(
    data: dict[str, Any],
    key: str,
    *,
    min_value: int,
    strict: bool = False,
) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer")
    if strict and value <= min_value:
        raise ValueError(f"{key} must be > {min_value}")
    if not strict and value < min_value:
        raise ValueError(f"{key} must be >= {min_value}")
    return value


def _require_float(
    data: dict[str, Any],
    key: str,
    *,
    min_value: float,
    strict: bool = False,
) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number")
    result = float(value)
    if result != result or result in (float("inf"), float("-inf")):
        raise ValueError(f"{key} must be finite")
    if strict and result <= min_value:
        raise ValueError(f"{key} must be > {min_value}")
    if not strict and result < min_value:
        raise ValueError(f"{key} must be >= {min_value}")
    return result


@dataclass(frozen=True)
class SwarmDispatchRequest:
    """Validated input for R40-F43 R11 coding swarm dispatch."""

    issue_id: str
    issue_title: str
    acceptance_criteria: tuple[str, ...]
    target_branch: str
    estimated_tokens: int
    token_budget_cap: int
    max_cost_usd: float
    estimated_cost_usd: float
    allowed_branch_prefixes: tuple[str, ...] = field(
        default=DEFAULT_ALLOWED_BRANCH_PREFIXES
    )

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> SwarmDispatchRequest:
        """Validate and construct a SwarmDispatchRequest from a dict."""
        if not isinstance(payload, dict):
            raise ValueError("payload must be a dictionary")

        issue_id = _require_non_empty_str(payload, "issue_id")
        issue_title = _require_non_empty_str(payload, "issue_title")
        acceptance_criteria = _require_str_list(
            payload, "acceptance_criteria", default=[], allow_empty=True
        )
        target_branch = _require_non_empty_str(payload, "target_branch")
        allowed_prefixes = _require_str_list(
            payload,
            "allowed_branch_prefixes",
            default=list(DEFAULT_ALLOWED_BRANCH_PREFIXES),
            allow_empty=False,
        )
        estimated_tokens = _require_int(
            payload, "estimated_tokens", min_value=0, strict=False
        )
        token_budget_cap = _require_int(
            payload, "token_budget_cap", min_value=0, strict=True
        )
        max_cost_usd = _require_float(
            payload, "max_cost_usd", min_value=0.0, strict=True
        )
        estimated_cost_usd = _require_float(
            payload, "estimated_cost_usd", min_value=0.0, strict=False
        )

        return cls(
            issue_id=issue_id,
            issue_title=issue_title,
            acceptance_criteria=tuple(acceptance_criteria),
            target_branch=target_branch,
            allowed_branch_prefixes=tuple(allowed_prefixes),
            estimated_tokens=estimated_tokens,
            token_budget_cap=token_budget_cap,
            max_cost_usd=max_cost_usd,
            estimated_cost_usd=estimated_cost_usd,
        )
