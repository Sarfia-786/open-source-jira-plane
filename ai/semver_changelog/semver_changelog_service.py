"""Domain service for R40-F54 automated SemVer changelog publisher."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from .semver_changelog_schema import (
    SCHEMA_VERSION,
    ChangelogEntry,
    SemverChangelogRequest,
)

FEATURE_ID = "R40-F54"
EVENT_TYPE = "com.kestrel.r40.automated_semver_changelog_release_publisher.v1"
SLA_TARGET_MS = 250.0
_SECTION_ORDER: tuple[tuple[str, str], ...] = (
    ("breaking", "Breaking Changes"),
    ("feat", "Features"),
    ("fix", "Fixes"),
    ("chore", "Maintenance"),
)


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to deterministic UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _compute_next_version(
    current_version: str,
    entries: list[ChangelogEntry],
) -> tuple[str, str]:
    """Compute the next SemVer version and bump type."""
    major_s, minor_s, patch_s = current_version.split(".")
    major, minor, patch = int(major_s), int(minor_s), int(patch_s)

    change_types = {entry.change_type for entry in entries}
    if "breaking" in change_types:
        return f"{major + 1}.0.0", "major"
    if "feat" in change_types:
        return f"{major}.{minor + 1}.0", "minor"
    if "fix" in change_types or "chore" in change_types:
        return f"{major}.{minor}.{patch + 1}", "patch"
    return current_version, "none"


def _render_markdown(
    next_version: str,
    public_entries: list[ChangelogEntry],
) -> str:
    """Render a deterministic Markdown changelog section."""
    lines: list[str] = [f"## {next_version}"]
    if not public_entries:
        lines.extend(["", "No public changes."])
        return "\n".join(lines)

    for change_type, heading in _SECTION_ORDER:
        grouped = sorted(
            (e for e in public_entries if e.change_type == change_type),
            key=lambda item: item.id,
        )
        if not grouped:
            continue
        lines.extend(["", f"### {heading}"])
        for entry in grouped:
            lines.append(f"- {entry.title} ({entry.id})")
    return "\n".join(lines)


def publish_semver_changelog(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: SemverChangelogRequest,
    start_perf: float | None = None,
) -> dict[str, Any]:
    """Filter public entries, bump SemVer, and render signed CloudEvent."""
    started = time.perf_counter() if start_perf is None else start_perf

    public_entries = [
        entry for entry in request.entries if entry.visibility == "public"
    ]
    filtered_internal_count = len(request.entries) - len(public_entries)
    next_version, bump_type = _compute_next_version(
        request.current_version,
        public_entries,
    )
    changelog_markdown = _render_markdown(next_version, public_entries)
    published_entry_ids = sorted(entry.id for entry in public_entries)

    domain_state: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "current_version": request.current_version,
        "next_version": next_version,
        "bump_type": bump_type,
        "public_tag_filter_applied": True,
        "filtered_internal_count": filtered_internal_count,
        "published_entry_count": len(public_entries),
        "published_entry_ids": published_entry_ids,
        "changelog_markdown": changelog_markdown,
    }

    digest_sha256 = hashlib.sha256(
        _canonical_json_bytes(domain_state)
    ).hexdigest()

    event_seed = f"{tenant_id}:{idempotency_key}:{FEATURE_ID}".encode("utf-8")
    event_id = hashlib.sha256(event_seed).hexdigest()[:32]
    event_data = {
        **domain_state,
        "digest_sha256": digest_sha256,
    }

    cloudevent: dict[str, Any] = {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:tenant:{tenant_id}:semver-changelog",
        "type": EVENT_TYPE,
        "subject": next_version,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "data": event_data,
    }

    measured_latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    sla_met = measured_latency_ms <= SLA_TARGET_MS

    return {
        **event_data,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "sla_met": sla_met,
        "measured_latency_ms": measured_latency_ms,
    }
