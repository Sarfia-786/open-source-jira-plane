"""Standalone L1 SaaS web application module (R40-F38)."""

from __future__ import annotations

from apps.standalone_web.standalone_web_application_adapter import (
    StandaloneWebApplicationAdapter,
    execute_r40_f38,
)
from apps.standalone_web.standalone_web_application_schema import (
    DEFAULT_ROUTES,
    EVENT_TYPE,
    FEATURE_ID,
    MAX_ONBOARDING_TARGET_SECONDS,
    SCHEMA_VERSION,
    VALID_WCAG_LEVELS,
    WEBSHELL_CONTRACT,
    StandaloneWebApplicationRequest,
    validate_standalone_web_payload,
)
from apps.standalone_web.standalone_web_application_service import (
    StandaloneWebApplicationService,
)

__all__ = [
    "DEFAULT_ROUTES",
    "EVENT_TYPE",
    "FEATURE_ID",
    "MAX_ONBOARDING_TARGET_SECONDS",
    "SCHEMA_VERSION",
    "StandaloneWebApplicationAdapter",
    "StandaloneWebApplicationRequest",
    "StandaloneWebApplicationService",
    "VALID_WCAG_LEVELS",
    "WEBSHELL_CONTRACT",
    "execute_r40_f38",
    "validate_standalone_web_payload",
]
