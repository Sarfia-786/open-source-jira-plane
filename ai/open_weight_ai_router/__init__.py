"""R40-F79: Open-Weight AI Model Research."""

from .open_weight_ai_router_adapter import OpenWeightAiRouterAdapter
from .open_weight_ai_router_schema import (
    OpenWeightAiRouterInput,
    validate_open_weight_ai_router_input,
)
from .open_weight_ai_router_service import execute_r40_f79

__all__ = [
    "execute_r40_f79",
    "OpenWeightAiRouterAdapter",
    "OpenWeightAiRouterInput",
    "validate_open_weight_ai_router_input",
]
