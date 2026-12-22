"""R40-F72: Bidirectional R21 Chatwoot Support-to-Bug Bridge."""

from .chatwoot_bridge_adapter import ChatwootBridgeAdapter
from .chatwoot_bridge_schema import (
    ChatwootBridgeInput,
    validate_chatwoot_bridge_input,
)
from .chatwoot_bridge_service import execute_r40_f72

__all__ = [
    "execute_r40_f72",
    "ChatwootBridgeAdapter",
    "ChatwootBridgeInput",
    "validate_chatwoot_bridge_input",
]
