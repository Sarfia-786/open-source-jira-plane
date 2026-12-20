"""Schema validation for R40-F33 i18n, RTL, and compliance packs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F33"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.full_i18n_rtl_regional_compliance_pack.v1"
SLA_BUNDLE_GZIP_BYTES = 15360

DEFAULT_REGION_COMPLIANCE: tuple[str, ...] = ("GDPR",)
VALID_DIRECTIONS: frozenset[str] = frozenset({"ltr", "rtl"})
RTL_LANGUAGE_CODES: frozenset[str] = frozenset(
    {"ar", "dv", "fa", "he", "ps", "sd", "ug", "ur", "yi"}
)


def derive_direction(locale: str) -> str:
    """Derive text direction ('ltr' or 'rtl') from a BCP-47 locale tag."""
    primary = locale.strip().replace("_", "-").split("-", 1)[0].lower()
    if primary in RTL_LANGUAGE_CODES:
        return "rtl"
    return "ltr"


@dataclass(frozen=True)
class FullI18nRtlComplianceRequest:
    """Validated payload for R40-F33 compliance bundle compilation."""

    locale: str
    direction: str
    messages: dict[str, str]
    region_compliance: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize the validated request into a plain dictionary."""
        return {
            "locale": self.locale,
            "direction": self.direction,
            "messages": dict(self.messages),
            "region_compliance": list(self.region_compliance),
        }


def validate_i18n_payload(
    payload: dict[str, Any],
) -> FullI18nRtlComplianceRequest:
    """Validate an incoming R40-F33 payload dict or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    raw_locale = payload.get("locale")
    if not isinstance(raw_locale, str) or not raw_locale.strip():
        raise ValueError("locale must be a non-empty string")
    locale = raw_locale.strip()

    raw_direction = payload.get("direction")
    if raw_direction is None:
        direction = derive_direction(locale)
    else:
        if not isinstance(raw_direction, str):
            raise ValueError("direction must be 'ltr' or 'rtl'")
        direction = raw_direction.strip().lower()
        if direction not in VALID_DIRECTIONS:
            raise ValueError("direction must be 'ltr' or 'rtl'")

    raw_messages = payload.get("messages")
    if not isinstance(raw_messages, dict) or not raw_messages:
        raise ValueError("messages must be a non-empty dictionary")

    messages: dict[str, str] = {}
    for key, value in raw_messages.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("message keys must be non-empty strings")
        if not isinstance(value, str):
            raise ValueError(f"message value for '{key}' must be a string")
        messages[key] = value

    raw_compliance = payload.get("region_compliance")
    if raw_compliance is None:
        region_compliance = DEFAULT_REGION_COMPLIANCE
    else:
        if not isinstance(raw_compliance, list):
            raise ValueError("region_compliance must be a list of strings")
        cleaned: list[str] = []
        for item in raw_compliance:
            if not isinstance(item, str) or not item.strip():
                raise ValueError(
                    "region_compliance entries must be non-empty strings"
                )
            cleaned.append(item.strip())
        region_compliance = tuple(cleaned)

    return FullI18nRtlComplianceRequest(
        locale=locale,
        direction=direction,
        messages=messages,
        region_compliance=region_compliance,
    )
