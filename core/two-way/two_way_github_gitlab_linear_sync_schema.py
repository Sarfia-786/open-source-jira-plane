"""R40-F06 schema: Two-Way GitHub/GitLab/Linear Sync (internal.core.v1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F06"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.two_way_github_gitlab_linear_sync.v1"

ALLOWED_PROVIDERS = frozenset({"github", "gitlab", "linear"})
ALLOWED_DIRECTIONS = frozenset({"inbound", "outbound", "bidirectional"})
ALLOWED_CONFLICT_POLICIES = frozenset(
    {"last_write_wins", "plane_authoritative", "remote_authoritative"}
)


@dataclass(frozen=True)
class SyncRecord:
    provider: str
    external_id: str
    title: str
    rank: int
    updated_at_epoch: int
    allowed_tenants: tuple[str, ...]
    permission_bitmask: int = 0xFFFFFFFF
    plane_updated_at_epoch: int = 0
    state: str = "open"
    project_slug: str = "default"
    module_slug: str = "core"


@dataclass(frozen=True)
class TwoWaySyncRequest:
    schema_version: str
    query: str
    providers: tuple[str, ...]
    records: tuple[SyncRecord, ...]
    max_results: int
    sync_direction: str = "bidirectional"
    conflict_policy: str = "last_write_wins"
    required_permission_mask: int = 1
    memory_ceiling_mb: int = 512
    cursor: str = ""
    webhook_provider: str = ""
    webhook_signature: str = ""
    webhook_payload_raw: str = ""


def validate_two_way_sync_payload(
    payload: dict[str, Any]
) -> TwoWaySyncRequest:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")

    schema_version = str(payload.get("schema_version", "")).strip()
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"schema_version must be '{SCHEMA_VERSION}', got '{schema_version}'."
        )

    query = str(payload.get("query", "")).strip()
    if not query or len(query) > 512:
        raise ValueError("query must be a non-empty string (<= 512 chars).")

    raw_providers = payload.get("providers")
    if not isinstance(raw_providers, list) or not raw_providers:
        raise ValueError("providers must be a non-empty list.")
    providers: list[str] = []
    for item in raw_providers:
        p = str(item).strip().lower()
        if p not in ALLOWED_PROVIDERS:
            raise ValueError(
                f"Unsupported provider '{p}'. Allowed: {sorted(ALLOWED_PROVIDERS)}."
            )
        if p not in providers:
            providers.append(p)

    sync_direction = (
        str(payload.get("sync_direction", "bidirectional")).strip().lower()
    )
    if sync_direction not in ALLOWED_DIRECTIONS:
        raise ValueError(
            f"sync_direction must be one of {sorted(ALLOWED_DIRECTIONS)}."
        )

    conflict_policy = (
        str(payload.get("conflict_policy", "last_write_wins")).strip().lower()
    )
    if conflict_policy not in ALLOWED_CONFLICT_POLICIES:
        raise ValueError(
            f"conflict_policy must be one of {sorted(ALLOWED_CONFLICT_POLICIES)}."
        )

    required_permission_mask = int(payload.get("required_permission_mask", 1))
    if required_permission_mask < 0:
        raise ValueError("required_permission_mask must be >= 0.")

    memory_ceiling_mb = int(payload.get("memory_ceiling_mb", 512))
    if memory_ceiling_mb < 1 or memory_ceiling_mb > 512:
        raise ValueError(
            "memory_ceiling_mb must be between 1 and 512 (hard 512 MB ceiling)."
        )

    raw_records = payload.get("records", [])
    if not isinstance(raw_records, list):
        raise ValueError("records must be a list.")

    parsed_records: list[SyncRecord] = []
    for idx, rec in enumerate(raw_records):
        if not isinstance(rec, dict):
            raise ValueError(f"records[{idx}] must be an object.")
        provider = str(rec.get("provider", "")).strip().lower()
        if provider not in ALLOWED_PROVIDERS:
            raise ValueError(
                f"records[{idx}].provider '{provider}' is invalid."
            )
        external_id = str(rec.get("external_id", "")).strip()
        if not external_id:
            raise ValueError(f"records[{idx}].external_id is required.")
        title = str(rec.get("title", "")).strip() or external_id
        rank = int(rec.get("rank", idx + 1))
        if rank < 1:
            raise ValueError(f"records[{idx}].rank must be >= 1.")
        updated_at = int(rec.get("updated_at_epoch", 0))
        plane_updated_at = int(rec.get("plane_updated_at_epoch", 0))
        perm_mask = int(rec.get("permission_bitmask", 0xFFFFFFFF))
        allowed_raw = rec.get("allowed_tenants", [])
        if not isinstance(allowed_raw, list):
            raise ValueError(f"records[{idx}].allowed_tenants must be a list.")
        allowed_tenants = tuple(
            str(t).strip() for t in allowed_raw if str(t).strip()
        )
        parsed_records.append(
            SyncRecord(
                provider=provider,
                external_id=external_id,
                title=title,
                rank=rank,
                updated_at_epoch=updated_at,
                allowed_tenants=allowed_tenants,
                permission_bitmask=perm_mask,
                plane_updated_at_epoch=plane_updated_at,
                state=str(rec.get("state", "open")).strip() or "open",
                project_slug=(
                    str(rec.get("project_slug", "default")).strip()
                    or "default"
                ),
                module_slug=(
                    str(rec.get("module_slug", "core")).strip() or "core"
                ),
            )
        )

    max_results = int(payload.get("max_results", 20))
    if max_results < 1 or max_results > 500:
        raise ValueError("max_results must be between 1 and 500.")

    return TwoWaySyncRequest(
        schema_version=schema_version,
        query=query,
        providers=tuple(providers),
        records=tuple(parsed_records),
        max_results=max_results,
        sync_direction=sync_direction,
        conflict_policy=conflict_policy,
        required_permission_mask=required_permission_mask,
        memory_ceiling_mb=memory_ceiling_mb,
        cursor=str(payload.get("cursor", "")).strip(),
        webhook_provider=str(payload.get("webhook_provider", ""))
        .strip()
        .lower(),
        webhook_signature=str(payload.get("webhook_signature", "")).strip(),
        webhook_payload_raw=str(payload.get("webhook_payload_raw", "")),
    )
