"""Schema validation for R40-F48 PlaneQL compiler requests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
MAX_NL_QUERY_LENGTH = 1000
ALLOWLISTED_FIELDS = frozenset(
    {"priority", "status", "assignee", "label", "cycle"}
)
DISALLOWED_TOKENS = (
    ";",
    "--",
    "DROP ",
    "UNION ",
    "DELETE ",
    "EXEC ",
    "/*",
)


@dataclass(frozen=True)
class PlaneQLCompileRequest:
    """Validated input request for natural-language PlaneQL compilation."""

    nl_query: str
    view_name: str
    rbac_scopes: tuple[str, ...]
    schema_version: str = SCHEMA_VERSION


def _reject_disallowed_tokens(text: str) -> None:
    """Raise ValueError if text contains SQL injection or banned tokens."""
    upper_text = text.upper()
    for token in DISALLOWED_TOKENS:
        if token in upper_text:
            msg = f"Disallowed token detected in nl_query: {token.strip()!r}"
            raise ValueError(msg)


def validate_planeql_request(payload: dict[str, Any]) -> PlaneQLCompileRequest:
    """Validate and normalize an R40-F48 request payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")

    nl_query = payload.get("nl_query")
    if not isinstance(nl_query, str) or not nl_query.strip():
        raise ValueError("nl_query must be a non-empty str")
    if len(nl_query) > MAX_NL_QUERY_LENGTH:
        msg = f"nl_query exceeds max length of {MAX_NL_QUERY_LENGTH} chars"
        raise ValueError(msg)
    _reject_disallowed_tokens(nl_query)

    view_name = payload.get("view_name")
    if not isinstance(view_name, str):
        raise ValueError("view_name must be a str")

    raw_scopes = payload.get("rbac_scopes")
    if not isinstance(raw_scopes, list):
        raise ValueError("rbac_scopes must be a list[str]")
    scopes: list[str] = []
    for item in raw_scopes:
        if not isinstance(item, str):
            raise ValueError("rbac_scopes entries must be str")
        scopes.append(item)

    return PlaneQLCompileRequest(
        nl_query=nl_query.strip(),
        view_name=view_name.strip(),
        rbac_scopes=tuple(scopes),
        schema_version=schema_version,
    )
