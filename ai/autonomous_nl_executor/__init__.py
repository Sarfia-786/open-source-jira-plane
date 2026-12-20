"""R40-F80: Autonomous Natural-Language AI Execution."""

from .autonomous_nl_executor_adapter import AutonomousNlExecutorAdapter
from .autonomous_nl_executor_schema import (
    AutonomousNlExecutorInput,
    validate_autonomous_nl_executor_input,
)
from .autonomous_nl_executor_service import execute_r40_f80

__all__ = [
    "execute_r40_f80",
    "AutonomousNlExecutorAdapter",
    "AutonomousNlExecutorInput",
    "validate_autonomous_nl_executor_input",
]
