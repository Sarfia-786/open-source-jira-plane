"""Schema and strict JSON-Schema validator for R40-F12 MCP gateway."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F12"
SCHEMA_VERSION = "contracts.mcp.gateway.v1"
EVENT_TYPE = "com.kestrel.r40.typed_mcp_server_tool_schema_contract.v1"

MAX_TOOL_NAME_LENGTH = 128
ALLOWED_HITL_STATES = frozenset(
    {"none", "pending_approval", "approved", "rejected"}
)
ALLOWED_JSON_TYPES = frozenset(
    {"string", "integer", "number", "boolean", "array", "object"}
)


@dataclass(frozen=True)
class MCPGatewayRequest:
    """Validated R40-F12 MCP tool invocation envelope."""

    schema_version: str
    tool_name: str
    required_capability: str
    granted_capabilities: tuple[str, ...]
    tool_schema: dict[str, Any]
    arguments: dict[str, Any]
    requires_hitl_approval: bool
    hitl_approval_state: str
    capability_token: str | None


def _require_non_empty_str(
    value: Any, field_name: str, *, max_len: int | None = None
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field_name}' must be a non-empty string.")
    cleaned = value.strip()
    if max_len is not None and len(cleaned) > max_len:
        raise ValueError(
            f"'{field_name}' must be at most {max_len} characters."
        )
    return cleaned


def _validate_numeric_bound(value: Any, bound_name: str, prop: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"tool_schema.properties.{prop}.{bound_name} must be numeric."
        )
    return float(value)


def _validate_int_bound(value: Any, bound_name: str, prop: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            f"tool_schema.properties.{prop}.{bound_name} must be int >= 0."
        )
    return value


def _validate_tool_schema(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("'tool_schema' must be a dictionary.")

    properties = raw.get("properties")
    if not isinstance(properties, dict):
        raise ValueError("'tool_schema.properties' must be a dictionary.")

    validated_props: dict[str, dict[str, Any]] = {}
    for prop_name, prop_def in properties.items():
        if not isinstance(prop_name, str) or not prop_name.strip():
            raise ValueError("Schema property names must be non-empty strs.")
        if not isinstance(prop_def, dict):
            raise ValueError(
                f"tool_schema.properties.{prop_name} must be a dictionary."
            )
        prop_type = prop_def.get("type")
        if prop_type not in ALLOWED_JSON_TYPES:
            raise ValueError(
                f"Unsupported type '{prop_type}' for property '{prop_name}'."
            )

        clean_def: dict[str, Any] = {"type": prop_type}
        if "minimum" in prop_def:
            clean_def["minimum"] = _validate_numeric_bound(
                prop_def["minimum"], "minimum", prop_name
            )
        if "maximum" in prop_def:
            clean_def["maximum"] = _validate_numeric_bound(
                prop_def["maximum"], "maximum", prop_name
            )
        if "minLength" in prop_def:
            clean_def["minLength"] = _validate_int_bound(
                prop_def["minLength"], "minLength", prop_name
            )
        if "maxLength" in prop_def:
            clean_def["maxLength"] = _validate_int_bound(
                prop_def["maxLength"], "maxLength", prop_name
            )
        validated_props[prop_name] = clean_def

    raw_required = raw.get("required", [])
    if not isinstance(raw_required, list) or not all(
        isinstance(item, str) and item.strip() for item in raw_required
    ):
        raise ValueError(
            "'tool_schema.required' must be a list of non-empty strings."
        )

    additional_props = raw.get("additionalProperties", False)
    if not isinstance(additional_props, bool):
        raise ValueError("'tool_schema.additionalProperties' must be a bool.")

    return {
        "properties": validated_props,
        "required": list(raw_required),
        "additionalProperties": additional_props,
    }


def _check_json_type(value: Any, expected_type: str, key: str) -> None:
    if expected_type == "string":
        valid = isinstance(value, str)
    elif expected_type == "integer":
        valid = isinstance(value, int) and not isinstance(value, bool)
    elif expected_type == "number":
        valid = isinstance(value, (int, float)) and not isinstance(value, bool)
    elif expected_type == "boolean":
        valid = isinstance(value, bool)
    elif expected_type == "array":
        valid = isinstance(value, list)
    elif expected_type == "object":
        valid = isinstance(value, dict)
    else:
        valid = False

    if not valid:
        raise ValueError(
            f"Argument '{key}' failed type check: expected '{expected_type}'."
        )


def validate_arguments_against_schema(
    tool_schema: dict[str, Any], arguments: dict[str, Any]
) -> None:
    """Strictly validate invocation arguments against the tool JSON-Schema."""
    if not isinstance(arguments, dict):
        raise ValueError("'arguments' must be a dictionary.")

    properties: dict[str, dict[str, Any]] = tool_schema["properties"]
    required: list[str] = tool_schema["required"]
    additional_allowed: bool = tool_schema["additionalProperties"]

    for req_key in required:
        if req_key not in arguments:
            raise ValueError(f"Missing required argument: '{req_key}'.")

    if not additional_allowed:
        unknown = sorted(set(arguments.keys()) - set(properties.keys()))
        if unknown:
            raise ValueError(
                f"Unknown argument(s) not allowed by schema: {unknown}."
            )

    for key, value in arguments.items():
        if key not in properties:
            continue
        spec = properties[key]
        expected_type = spec["type"]
        _check_json_type(value, expected_type, key)

        if expected_type in ("integer", "number"):
            if "minimum" in spec and value < spec["minimum"]:
                raise ValueError(
                    f"Argument '{key}' ({value}) < minimum {spec['minimum']}."
                )
            if "maximum" in spec and value > spec["maximum"]:
                raise ValueError(
                    f"Argument '{key}' ({value}) > maximum {spec['maximum']}."
                )

        if expected_type == "string":
            if "minLength" in spec and len(value) < spec["minLength"]:
                raise ValueError(
                    f"Argument '{key}' length < minLength {spec['minLength']}."
                )
            if "maxLength" in spec and len(value) > spec["maxLength"]:
                raise ValueError(
                    f"Argument '{key}' length > maxLength {spec['maxLength']}."
                )


def validate_mcp_payload(payload: dict[str, Any]) -> MCPGatewayRequest:
    """Validate an R40-F12 MCP gateway payload and its tool arguments."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dictionary.")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version: expected '{SCHEMA_VERSION}'."
        )

    tool_name = _require_non_empty_str(
        payload.get("tool_name"),
        "tool_name",
        max_len=MAX_TOOL_NAME_LENGTH,
    )
    required_capability = _require_non_empty_str(
        payload.get("required_capability"), "required_capability"
    )

    raw_granted = payload.get("granted_capabilities")
    if not isinstance(raw_granted, list) or not all(
        isinstance(cap, str) and cap.strip() for cap in raw_granted
    ):
        raise ValueError(
            "'granted_capabilities' must be a list of non-empty strings."
        )
    granted_capabilities = tuple(cap.strip() for cap in raw_granted)

    tool_schema = _validate_tool_schema(payload.get("tool_schema"))
    arguments = payload.get("arguments")
    validate_arguments_against_schema(tool_schema, arguments)

    requires_hitl = payload.get("requires_hitl_approval", False)
    if not isinstance(requires_hitl, bool):
        raise ValueError("'requires_hitl_approval' must be a boolean.")

    hitl_state = payload.get("hitl_approval_state", "none")
    if hitl_state not in ALLOWED_HITL_STATES:
        raise ValueError(
            "'hitl_approval_state' must be one of "
            "'none', 'pending_approval', 'approved', or 'rejected'."
        )

    capability_token = payload.get("capability_token")
    if capability_token is not None and (
        not isinstance(capability_token, str) or not capability_token.strip()
    ):
        raise ValueError(
            "'capability_token' must be a non-empty string when provided."
        )

    return MCPGatewayRequest(
        schema_version=schema_version,
        tool_name=tool_name,
        required_capability=required_capability,
        granted_capabilities=granted_capabilities,
        tool_schema=tool_schema,
        arguments=dict(arguments),
        requires_hitl_approval=requires_hitl,
        hitl_approval_state=hitl_state,
        capability_token=(
            capability_token.strip() if capability_token is not None else None
        ),
    )
