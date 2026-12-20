"""R40-F66: Jira / Linear / Shortcut Shadow-Sync Migrator."""

from .shadow_migrator_adapter import ShadowMigratorAdapter
from .shadow_migrator_schema import (
    ShadowMigratorInput,
    validate_shadow_migrator_input,
)
from .shadow_migrator_service import execute_r40_f66

__all__ = [
    "execute_r40_f66",
    "ShadowMigratorAdapter",
    "ShadowMigratorInput",
    "validate_shadow_migrator_input",
]
