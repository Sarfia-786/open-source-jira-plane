"""Schema and strict input validation for R40-F19 onboarding importer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F19"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.zero_friction_importer_interactive_templates.v1"
ENTITY_TABLE = "open_source_jira_plane_onboarding_progress_f19"

VALID_PLATFORMS: frozenset[str] = frozenset(
    {"jira", "linear", "csv", "trello"}
)
VALID_TEMPLATES: frozenset[str] = frozenset(
    {"agile_sprint", "kanban_flow", "bug_triage", "product_roadmap"}
)
VALID_STEPS: frozenset[str] = frozenset(
    {"connect", "map_fields", "preview", "import", "completed"}
)


@dataclass(frozen=True)
class ImportItem:
    """Validated work-item entry from an external source."""

    external_id: str
    title: str
    status: str | None = None
    priority: str | None = None


@dataclass(frozen=True)
class ImporterInput:
    """Validated input payload for R40-F19."""

    source_platform: str
    template_id: str
    current_step: str
    items: tuple[ImportItem, ...]
    dry_run: bool


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _optional_str(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string if provided")
    stripped = value.strip()
    return stripped or None


def validate_importer_payload(payload: Any) -> ImporterInput:
    """Validate and normalize the R40-F19 importer request payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    platform = payload.get("source_platform", "jira")
    if not isinstance(platform, str) or platform not in VALID_PLATFORMS:
        allowed = ", ".join(sorted(VALID_PLATFORMS))
        raise ValueError(f"source_platform must be one of: {allowed}")

    template_id = payload.get("template_id", "agile_sprint")
    if not isinstance(template_id, str) or template_id not in VALID_TEMPLATES:
        allowed = ", ".join(sorted(VALID_TEMPLATES))
        raise ValueError(f"template_id must be one of: {allowed}")

    current_step = payload.get("current_step", "map_fields")
    if not isinstance(current_step, str) or current_step not in VALID_STEPS:
        allowed = ", ".join(sorted(VALID_STEPS))
        raise ValueError(f"current_step must be one of: {allowed}")

    dry_run = payload.get("dry_run", True)
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")

    raw_items = payload.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("items must be a non-empty list of dicts")

    items: list[ImportItem] = []
    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            raise ValueError(f"items[{idx}] must be a dict")
        items.append(
            ImportItem(
                external_id=_require_non_empty_str(
                    entry.get("external_id"), f"items[{idx}].external_id"
                ),
                title=_require_non_empty_str(
                    entry.get("title"), f"items[{idx}].title"
                ),
                status=_optional_str(
                    entry.get("status"), f"items[{idx}].status"
                ),
                priority=_optional_str(
                    entry.get("priority"), f"items[{idx}].priority"
                ),
            )
        )

    return ImporterInput(
        source_platform=platform,
        template_id=template_id,
        current_step=current_step,
        items=tuple(items),
        dry_run=dry_run,
    )
