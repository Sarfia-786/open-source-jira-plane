"""Standalone desktop application module (R40-F39)."""

from __future__ import annotations

from apps.standalone_desktop.standalone_desktop_application_adapter import (
    StandaloneDesktopApplicationAdapter,
    execute_r40_f39,
)
from apps.standalone_desktop.standalone_desktop_application_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    PLATFORM_KEYCHAIN_MAP,
    SCHEMA_VERSION,
    SHELL_CONTRACT,
    VALID_KEYCHAIN_BACKENDS,
    VALID_PLATFORMS,
    PendingDelta,
    StandaloneDesktopApplicationRequest,
    validate_standalone_desktop_payload,
)
from apps.standalone_desktop.standalone_desktop_application_service import (
    StandaloneDesktopApplicationService,
)

__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "PLATFORM_KEYCHAIN_MAP",
    "PendingDelta",
    "SCHEMA_VERSION",
    "SHELL_CONTRACT",
    "StandaloneDesktopApplicationAdapter",
    "StandaloneDesktopApplicationRequest",
    "StandaloneDesktopApplicationService",
    "VALID_KEYCHAIN_BACKENDS",
    "VALID_PLATFORMS",
    "execute_r40_f39",
    "validate_standalone_desktop_payload",
]
