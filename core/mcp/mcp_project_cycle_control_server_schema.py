"""R40-F08 MCP Project & Cycle Control Server schema definitions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
FEATURE_ID = "R40-F08"
EVENT_TYPE = "com.kestrel.r40.mcp_project_cycle_control_server.v1"

DEFAULT_ABI_VERSION = "1.0.0"
MIN_CPU_LIMIT_MS = 1
MAX_CPU_LIMIT_MS = 5000
MIN_MEMORY_LIMIT_MB = 1
MAX_MEMORY_LIMIT_MB = 512

_SERVER_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
_ABI_VERSION_RE = re.compile(
    r"^[0-9]+\.[0-9]+\.[0-9]+(?:[a-zA-Z0-9._+-]{0,32})?$"
)
_CAPABILITY_RE = re.compile(r"^[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*$")
_TOOL_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")


@dataclass(frozen=True)
class MCPToolSpec:
    """Validated specification for a single MCP tool entry."""

    name: str
    scope: str
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize tool specification into a JSON-safe dictionary."""
        return {
            "name": self.name,
            "scope": self.scope,
            "description": self.description,
            "parameters": dict(self.parameters),
        }


@dataclass(frozen=True)
class MCPControlRequest:
    """Validated control request for R40-F08 MCP server orchestration."""

    schema_version: str
    server_name: str
    abi_version: str
    cpu_limit_ms: int
    memory_limit_mb: int
    capabilities: tuple[str, ...]
    tools: tuple[MCPToolSpec, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize validated request into a canonical dictionary."""
        return {
            "schema_version": self.schema_version,
            "server_name": self.server_name,
            "abi_version": self.abi_version,
            "cpu_limit_ms": self.cpu_limit_ms,
            "memory_limit_mb": self.memory_limit_mb,
            "capabilities": list(self.capabilities),
            "tools": [tool.to_dict() for tool in self.tools],
        }


def _validate_int_bound(
    value: Any,
    *,
    field_name: str,
    minimum: int,
    maximum: int,
) -> int:
    """Validate an integer field within inclusive [minimum, maximum] bounds."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(
            f"{field_name} must be between {minimum} and {maximum}"
        )
    return value


def _validate_capabilities(raw_capabilities: Any) -> tuple[str, ...]:
    """Validate and deduplicate requested capability scopes."""
    if not isinstance(raw_capabilities, (list, tuple)) or not raw_capabilities:
        raise ValueError("capabilities must be a non-empty list of strings")

    validated: list[str] = []
    seen: set[str] = set()
    for item in raw_capabilities:
        if not isinstance(item, str) or not _CAPABILITY_RE.match(item):
            raise ValueError(f"invalid capability format: {item!r}")
        if item not in seen:
            seen.add(item)
            validated.append(item)
    return tuple(validated)


def _validate_tools(
    raw_tools: Any,
    *,
    requested_capabilities: frozenset[str],
) -> tuple[MCPToolSpec, ...]:
    """Validate MCP tool definitions and verify each tool scope."""
    if not isinstance(raw_tools, (list, tuple)) or not raw_tools:
        raise ValueError("tools must be a non-empty list of tool objects")

    specs: list[MCPToolSpec] = []
    seen_names: set[str] = set()
    for entry in raw_tools:
        if not isinstance(entry, dict):
            raise ValueError("each tool entry must be a dictionary")

        name = entry.get("name")
        if not isinstance(name, str) or not _TOOL_NAME_RE.match(name):
            raise ValueError(f"invalid tool name: {name!r}")
        if name in seen_names:
            raise ValueError(f"duplicate tool name: {name!r}")
        seen_names.add(name)

        scope = entry.get("scope")
        if not isinstance(scope, str) or not _CAPABILITY_RE.match(scope):
            raise ValueError(f"invalid tool scope: {scope!r}")
        if scope not in requested_capabilities:
            raise ValueError(
                f"tool {name!r} scope {scope!r} not in capabilities"
            )

        description = entry.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"tool {name!r} description must be a string")

        parameters = entry.get("parameters", {})
        if not isinstance(parameters, dict):
            raise ValueError(f"tool {name!r} parameters must be a dict")

        specs.append(
            MCPToolSpec(
                name=name,
                scope=scope,
                description=description,
                parameters=dict(parameters),
            )
        )
    return tuple(specs)


def validate_mcp_control_payload(payload: dict[str, Any]) -> MCPControlRequest:
    """Validate an R40-F08 MCP Project & Cycle Control request payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be {SCHEMA_VERSION!r}, "
            f"got {schema_version!r}"
        )

    server_name = payload.get("server_name")
    if not isinstance(server_name, str) or not _SERVER_NAME_RE.match(
        server_name
    ):
        raise ValueError(f"invalid server_name: {server_name!r}")

    abi_version = payload.get("abi_version", DEFAULT_ABI_VERSION)
    if not isinstance(abi_version, str) or not _ABI_VERSION_RE.match(
        abi_version
    ):
        raise ValueError(f"invalid abi_version: {abi_version!r}")

    cpu_limit_ms = _validate_int_bound(
        payload.get("cpu_limit_ms"),
        field_name="cpu_limit_ms",
        minimum=MIN_CPU_LIMIT_MS,
        maximum=MAX_CPU_LIMIT_MS,
    )
    memory_limit_mb = _validate_int_bound(
        payload.get("memory_limit_mb"),
        field_name="memory_limit_mb",
        minimum=MIN_MEMORY_LIMIT_MB,
        maximum=MAX_MEMORY_LIMIT_MB,
    )

    capabilities = _validate_capabilities(payload.get("capabilities"))
    tools = _validate_tools(
        payload.get("tools"),
        requested_capabilities=frozenset(capabilities),
    )

    return MCPControlRequest(
        schema_version=schema_version,
        server_name=server_name,
        abi_version=abi_version,
        cpu_limit_ms=cpu_limit_ms,
        memory_limit_mb=memory_limit_mb,
        capabilities=capabilities,
        tools=tools,
    )
