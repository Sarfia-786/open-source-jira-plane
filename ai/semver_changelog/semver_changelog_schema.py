"""Input schema validation for R40-F54 SemVer changelog publisher."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
ALLOWED_CHANGE_TYPES = frozenset({"breaking", "feat", "fix", "chore"})
ALLOWED_VISIBILITIES = frozenset({"public", "internal"})
_SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")


@dataclass(frozen=True)
class ChangelogEntry:
    """Validated changelog entry item."""

    id: str
    title: str
    change_type: str
    visibility: str


@dataclass(frozen=True)
class SemverChangelogRequest:
    """Validated payload for SemVer bump and changelog publishing."""

    schema_version: str
    current_version: str
    entries: tuple[ChangelogEntry, ...]


def _require_non_empty_str(
    mapping: Mapping[str, Any],
    field_name: str,
    context: str,
) -> str:
    """Extract and validate a required non-empty string field."""
    value = mapping.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{context} field '{field_name}' must be a non-empty string"
        )
    return value.strip()


def _parse_entry(raw_entry: Any, index: int) -> ChangelogEntry:
    """Validate a single changelog entry dictionary."""
    context = f"entries[{index}]"
    if not isinstance(raw_entry, Mapping):
        raise ValueError(f"{context} must be a mapping")

    entry_id = _require_non_empty_str(raw_entry, "id", context)
    title = _require_non_empty_str(raw_entry, "title", context)
    change_type = _require_non_empty_str(raw_entry, "change_type", context)
    if change_type not in ALLOWED_CHANGE_TYPES:
        allowed = ", ".join(sorted(ALLOWED_CHANGE_TYPES))
        raise ValueError(
            f"{context} change_type '{change_type}' not in ({allowed})"
        )

    visibility = _require_non_empty_str(raw_entry, "visibility", context)
    if visibility not in ALLOWED_VISIBILITIES:
        allowed = ", ".join(sorted(ALLOWED_VISIBILITIES))
        raise ValueError(
            f"{context} visibility '{visibility}' not in ({allowed})"
        )

    return ChangelogEntry(
        id=entry_id,
        title=title,
        change_type=change_type,
        visibility=visibility,
    )


def parse_semver_changelog_request(
    payload: Mapping[str, Any],
) -> SemverChangelogRequest:
    """Validate and parse a raw SemVer changelog payload."""
    if not isinstance(payload, Mapping):
        raise ValueError("Payload must be a mapping")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must equal '{SCHEMA_VERSION}'")

    current_version = _require_non_empty_str(
        payload,
        "current_version",
        "payload",
    )
    if not _SEMVER_RE.match(current_version):
        raise ValueError("current_version must match SemVer X.Y.Z format")

    raw_entries = payload.get("entries")
    if not isinstance(raw_entries, list):
        raise ValueError("Field 'entries' must be a list")

    entries = tuple(
        _parse_entry(item, idx) for idx, item in enumerate(raw_entries)
    )
    return SemverChangelogRequest(
        schema_version=schema_version,
        current_version=current_version,
        entries=entries,
    )
