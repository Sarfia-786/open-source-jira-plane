"""Schema validation for R40-F38 standalone web application manifests."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F38"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.standalone_web_application.v1"
WEBSHELL_CONTRACT = "contracts.ui.webshell.npm.v1"
MAX_ONBOARDING_TARGET_SECONDS = 120

DEFAULT_ROUTES: tuple[str, ...] = (
    "/:ws/projects/:id/issues",
    "/:ws/cycles",
    "/:ws/pages",
    "/:ws/intake",
    "/space/:slug",
    "/:ws/settings",
)
DEFAULT_SSO_PROVIDERS: tuple[str, ...] = ("oidc", "saml")
VALID_WCAG_LEVELS: frozenset[str] = frozenset({"AA", "AAA"})

WORKSPACE_SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class StandaloneWebApplicationRequest:
    """Validated payload for R40-F38 standalone L1 web shell generation."""

    schema_version: str
    workspace_slug: str
    routes: tuple[str, ...]
    webshell_contract: str
    sso_providers: tuple[str, ...]
    wcag_level: str
    onboarding_target_seconds: int
    kestrel_dependency_free: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize the validated request into a plain dictionary."""
        return {
            "schema_version": self.schema_version,
            "workspace_slug": self.workspace_slug,
            "routes": list(self.routes),
            "webshell_contract": self.webshell_contract,
            "sso_providers": list(self.sso_providers),
            "wcag_level": self.wcag_level,
            "onboarding_target_seconds": self.onboarding_target_seconds,
            "kestrel_dependency_free": self.kestrel_dependency_free,
        }


def _validate_routes(raw_routes: Any) -> tuple[str, ...]:
    """Validate route templates or return default L1 web shell routes."""
    if raw_routes is None:
        return DEFAULT_ROUTES
    if not isinstance(raw_routes, (list, tuple)) or not raw_routes:
        raise ValueError("routes must be a non-empty list of route strings")
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_routes:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("each route must be a non-empty string")
        route = item.strip()
        if not route.startswith("/") or any(ch.isspace() for ch in route):
            raise ValueError(
                f"route '{route}' must start with '/' and have no whitespace"
            )
        if route not in seen:
            seen.add(route)
            cleaned.append(route)
    return tuple(cleaned)


def _validate_sso_providers(raw_providers: Any) -> tuple[str, ...]:
    """Validate SSO provider identifiers."""
    if raw_providers is None:
        return DEFAULT_SSO_PROVIDERS
    if not isinstance(raw_providers, (list, tuple)) or not raw_providers:
        raise ValueError(
            "sso_providers must be a non-empty list of provider strings"
        )
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_providers:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("sso_providers entries must be non-empty strings")
        provider = item.strip().lower()
        if provider not in seen:
            seen.add(provider)
            cleaned.append(provider)
    return tuple(cleaned)


def validate_standalone_web_payload(
    payload: dict[str, Any],
) -> StandaloneWebApplicationRequest:
    """Validate an incoming R40-F38 payload dict or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    raw_schema = payload.get("schema_version", SCHEMA_VERSION)
    if raw_schema != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    raw_slug = payload.get("workspace_slug")
    if not isinstance(raw_slug, str) or not raw_slug.strip():
        raise ValueError("workspace_slug must be a non-empty string")
    workspace_slug = raw_slug.strip().lower()
    if not WORKSPACE_SLUG_PATTERN.match(workspace_slug):
        raise ValueError(
            "workspace_slug must contain lowercase letters, digits, or hyphens"
        )

    routes = _validate_routes(payload.get("routes"))

    raw_contract = payload.get("webshell_contract", WEBSHELL_CONTRACT)
    if not isinstance(raw_contract, str) or raw_contract != WEBSHELL_CONTRACT:
        raise ValueError(f"webshell_contract must be '{WEBSHELL_CONTRACT}'")

    sso_providers = _validate_sso_providers(payload.get("sso_providers"))

    raw_wcag = payload.get("wcag_level", "AA")
    if not isinstance(raw_wcag, str):
        raise ValueError("wcag_level must be 'AA' or 'AAA'")
    wcag_level = raw_wcag.strip().upper()
    if wcag_level not in VALID_WCAG_LEVELS:
        raise ValueError("wcag_level must be 'AA' or 'AAA'")

    raw_onboarding = payload.get(
        "onboarding_target_seconds",
        MAX_ONBOARDING_TARGET_SECONDS,
    )
    if isinstance(raw_onboarding, bool) or not isinstance(raw_onboarding, int):
        raise ValueError("onboarding_target_seconds must be an integer")
    if raw_onboarding <= 0 or raw_onboarding > MAX_ONBOARDING_TARGET_SECONDS:
        raise ValueError(
            "onboarding_target_seconds must be between 1 and "
            f"{MAX_ONBOARDING_TARGET_SECONDS}"
        )

    raw_dep_free = payload.get("kestrel_dependency_free", True)
    if not isinstance(raw_dep_free, bool) or not raw_dep_free:
        raise ValueError("kestrel_dependency_free must be True")

    return StandaloneWebApplicationRequest(
        schema_version=raw_schema,
        workspace_slug=workspace_slug,
        routes=routes,
        webshell_contract=raw_contract,
        sso_providers=sso_providers,
        wcag_level=wcag_level,
        onboarding_target_seconds=raw_onboarding,
        kestrel_dependency_free=raw_dep_free,
    )
