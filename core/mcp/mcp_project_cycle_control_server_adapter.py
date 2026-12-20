"""R40-F08 MCP capability isolate scheduler and tool manifest registry."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Sequence

from core.mcp.mcp_project_cycle_control_server_schema import (
    MAX_CPU_LIMIT_MS,
    MAX_MEMORY_LIMIT_MB,
    MIN_CPU_LIMIT_MS,
    MIN_MEMORY_LIMIT_MB,
    SCHEMA_VERSION,
    MCPControlRequest,
    MCPToolSpec,
)

JSON_SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"

DEFAULT_CAPABILITY_ALLOWLIST: frozenset[str] = frozenset(
    {
        "cycles:read",
        "cycles:write",
        "projects:read",
        "projects:write",
        "issues:read",
        "issues:write",
        "modules:read",
        "modules:write",
        "states:read",
        "labels:read",
        "members:read",
        "workspace:read",
    }
)

_DEFAULT_TOOL_PARAMETERS: dict[str, dict[str, Any]] = {
    "list_cycles": {
        "properties": {
            "project_id": {
                "type": "string",
                "minLength": 1,
                "maxLength": 128,
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "default": 25,
            },
        },
        "required": ["project_id"],
    },
    "get_cycle": {
        "properties": {
            "project_id": {
                "type": "string",
                "minLength": 1,
                "maxLength": 128,
            },
            "cycle_id": {
                "type": "string",
                "minLength": 1,
                "maxLength": 128,
            },
        },
        "required": ["project_id", "cycle_id"],
    },
    "list_projects": {
        "properties": {
            "workspace_slug": {
                "type": "string",
                "minLength": 1,
                "maxLength": 128,
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "default": 25,
            },
        },
        "required": ["workspace_slug"],
    },
}


class CapabilityDeniedError(ValueError):
    """Raised when a requested capability is not in the explicit allowlist."""


class QuotaExceededError(ValueError):
    """Raised when requested CPU or memory limits violate quota bounds."""


def _sha256_canonical(data: Any) -> str:
    """Compute a deterministic SHA-256 hex digest over canonical JSON."""
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class CapabilityIsolateScheduler:
    """Deny-by-default capability scheduler with quota bounds and ABI hash."""

    def __init__(
        self,
        *,
        allowed_capabilities: frozenset[str] | None = None,
        max_cpu_limit_ms: int = MAX_CPU_LIMIT_MS,
        max_memory_limit_mb: int = MAX_MEMORY_LIMIT_MB,
    ) -> None:
        self._allowed_capabilities: frozenset[str] = (
            DEFAULT_CAPABILITY_ALLOWLIST
            if allowed_capabilities is None
            else frozenset(allowed_capabilities)
        )
        self._max_cpu_limit_ms = max_cpu_limit_ms
        self._max_memory_limit_mb = max_memory_limit_mb

    @property
    def allowed_capabilities(self) -> frozenset[str]:
        """Return the explicit capability allowlist."""
        return self._allowed_capabilities

    def validate_capabilities(
        self,
        capabilities: Iterable[str],
    ) -> tuple[str, ...]:
        """Validate requested capabilities against the explicit allowlist."""
        requested = list(capabilities)
        if not requested:
            raise CapabilityDeniedError(
                "at least one allowed capability is required"
            )

        denied = sorted(
            {cap for cap in requested if cap not in self._allowed_capabilities}
        )
        if denied:
            raise CapabilityDeniedError(
                f"disallowed capabilities requested: {', '.join(denied)}"
            )
        return tuple(sorted(set(requested)))

    def enforce_quotas(
        self,
        *,
        cpu_limit_ms: int,
        memory_limit_mb: int,
    ) -> dict[str, Any]:
        """Enforce strict CPU and RAM isolate quota bounds."""
        if isinstance(cpu_limit_ms, bool) or not isinstance(cpu_limit_ms, int):
            raise QuotaExceededError("cpu_limit_ms must be an integer")
        if (
            cpu_limit_ms < MIN_CPU_LIMIT_MS
            or cpu_limit_ms > self._max_cpu_limit_ms
        ):
            raise QuotaExceededError(
                f"cpu_limit_ms {cpu_limit_ms} exceeds allowed range "
                f"[{MIN_CPU_LIMIT_MS}, {self._max_cpu_limit_ms}]"
            )

        if isinstance(memory_limit_mb, bool) or not isinstance(
            memory_limit_mb, int
        ):
            raise QuotaExceededError("memory_limit_mb must be an integer")
        if (
            memory_limit_mb < MIN_MEMORY_LIMIT_MB
            or memory_limit_mb > self._max_memory_limit_mb
        ):
            raise QuotaExceededError(
                f"memory_limit_mb {memory_limit_mb} exceeds allowed range "
                f"[{MIN_MEMORY_LIMIT_MB}, {self._max_memory_limit_mb}]"
            )

        return {
            "cpu_limit_ms": cpu_limit_ms,
            "memory_limit_mb": memory_limit_mb,
            "max_cpu_limit_ms": self._max_cpu_limit_ms,
            "max_memory_limit_mb": self._max_memory_limit_mb,
            "quota_enforced": True,
        }

    def compute_abi_lens_hash(
        self,
        *,
        server_name: str,
        abi_version: str,
        capabilities: Iterable[str],
        cpu_limit_ms: int,
        memory_limit_mb: int,
    ) -> str:
        """Compute deterministic SHA-256 ABI lens hash for the isolate."""
        lens_descriptor = {
            "schema_version": SCHEMA_VERSION,
            "server_name": server_name,
            "abi_version": abi_version,
            "capabilities": sorted(set(capabilities)),
            "cpu_limit_ms": cpu_limit_ms,
            "memory_limit_mb": memory_limit_mb,
        }
        return _sha256_canonical(lens_descriptor)

    def schedule_isolate(
        self,
        request: MCPControlRequest,
        *,
        tenant_id: str,
    ) -> dict[str, Any]:
        """Build a deterministic capability-bounded isolate execution plan."""
        granted = self.validate_capabilities(request.capabilities)
        granted_set = frozenset(granted)
        for tool in request.tools:
            if tool.scope not in granted_set:
                raise CapabilityDeniedError(
                    f"tool {tool.name!r} requires ungranted scope "
                    f"{tool.scope!r}"
                )

        quota = self.enforce_quotas(
            cpu_limit_ms=request.cpu_limit_ms,
            memory_limit_mb=request.memory_limit_mb,
        )
        abi_lens_hash = self.compute_abi_lens_hash(
            server_name=request.server_name,
            abi_version=request.abi_version,
            capabilities=granted,
            cpu_limit_ms=quota["cpu_limit_ms"],
            memory_limit_mb=quota["memory_limit_mb"],
        )

        return {
            "tenant_id": tenant_id,
            "server_name": request.server_name,
            "abi_version": request.abi_version,
            "abi_lens_hash": abi_lens_hash,
            "isolation_mode": "capability_sandbox",
            "policy": "deny_by_default",
            "granted_capabilities": list(granted),
            "cpu_limit_ms": quota["cpu_limit_ms"],
            "memory_limit_mb": quota["memory_limit_mb"],
            "quota_enforced": True,
        }


class ToolManifestRegistry:
    """Registry building versioned MCP tool manifests with JSON-Schema."""

    def _build_parameter_schema(self, tool: MCPToolSpec) -> dict[str, Any]:
        """Construct a strict JSON-Schema parameter spec for an MCP tool."""
        if tool.parameters:
            raw_props = tool.parameters.get("properties", tool.parameters)
            properties = dict(raw_props) if isinstance(raw_props, dict) else {}
            raw_req = tool.parameters.get("required", [])
            required = (
                [str(item) for item in raw_req]
                if isinstance(raw_req, (list, tuple))
                else []
            )
        else:
            preset = _DEFAULT_TOOL_PARAMETERS.get(tool.name, {})
            properties = dict(preset.get("properties", {}))
            required = list(preset.get("required", []))

        return {
            "$schema": JSON_SCHEMA_DRAFT,
            "type": "object",
            "properties": properties,
            "required": sorted(set(required)),
            "additionalProperties": False,
        }

    def build_manifest(
        self,
        *,
        server_name: str,
        abi_version: str,
        tools: Sequence[MCPToolSpec],
        version: int = 1,
    ) -> dict[str, Any]:
        """Build a versioned, hash-anchored MCP tool manifest descriptor."""
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValueError("version must be a positive integer")
        if version < 1:
            raise ValueError("version must be >= 1")

        descriptors: list[dict[str, Any]] = []
        for tool in sorted(tools, key=lambda item: item.name):
            input_schema = self._build_parameter_schema(tool)
            descriptor_body = {
                "name": tool.name,
                "scope": tool.scope,
                "description": tool.description or f"MCP tool {tool.name}",
                "input_schema": input_schema,
            }
            descriptors.append(
                {
                    **descriptor_body,
                    "descriptor_hash": _sha256_canonical(descriptor_body),
                }
            )

        manifest_body = {
            "manifest_version": version,
            "schema_version": SCHEMA_VERSION,
            "server_name": server_name,
            "abi_version": abi_version,
            "tool_count": len(descriptors),
            "tools": descriptors,
        }
        return {
            **manifest_body,
            "manifest_hash": _sha256_canonical(manifest_body),
        }
