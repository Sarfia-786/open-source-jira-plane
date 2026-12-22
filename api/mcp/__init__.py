"""Typed MCP Server & Tool-Schema Contract domain package (R40-F12)."""

from api.mcp.typed_mcp_server_tool_schema_contract_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
)
from api.mcp.typed_mcp_server_tool_schema_contract_service import (
    execute_mcp_gateway,
)

__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "execute_mcp_gateway",
]
