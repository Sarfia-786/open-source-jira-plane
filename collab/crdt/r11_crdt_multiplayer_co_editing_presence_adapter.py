"""Domain adapter for R40-F22 tenant-scoped CRDT state vector merging."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any


def canonical_sha256(data: Any) -> str:
    """Return a deterministic SHA-256 hex digest for JSON-serializable data."""
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def merge_crdt_state_and_presence(
    *,
    tenant_id: str,
    document_id: str,
    base_state_vector: dict[str, int],
    edits: list[dict[str, Any]],
    presence: list[dict[str, Any]],
    degraded_mode: bool = False,
) -> dict[str, Any]:
    """Filter items by tenant_id, merge state vector, and snapshot hash."""
    started = time.perf_counter()

    cross_tenant_dropped = 0
    authorized_edits: list[dict[str, Any]] = []
    for edit in edits:
        item_tenant = edit.get("tenant_id")
        if item_tenant is not None and item_tenant != tenant_id:
            cross_tenant_dropped += 1
            continue
        authorized_edits.append(edit)

    authorized_presence: list[dict[str, Any]] = []
    for entry in presence:
        item_tenant = entry.get("tenant_id")
        if item_tenant is not None and item_tenant != tenant_id:
            cross_tenant_dropped += 1
            continue
        authorized_presence.append(entry)

    merged: dict[str, int] = dict(base_state_vector)
    for edit in authorized_edits:
        client_id = edit["client_id"]
        clock = edit["clock"]
        prev_clock = merged.get(client_id, 0)
        if clock > prev_clock:
            merged[client_id] = clock

    merged_state_vector = {
        client_id: merged[client_id] for client_id in sorted(merged.keys())
    }
    applied_edits_count = len(authorized_edits)
    active_editors = sorted(
        {entry["actor_id"] for entry in authorized_presence}
        | {edit["client_id"] for edit in authorized_edits}
    )

    snapshot_material = {
        "tenant_id": tenant_id,
        "document_id": document_id,
        "merged_state_vector": merged_state_vector,
        "applied_edits_count": applied_edits_count,
        "active_editors": active_editors,
        "degraded_mode": degraded_mode,
    }
    snapshot_sha256 = canonical_sha256(snapshot_material)

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    propagation_ms = round(elapsed_ms, 4)

    return {
        "merged_state_vector": merged_state_vector,
        "applied_edits_count": applied_edits_count,
        "active_editors": active_editors,
        "cross_tenant_dropped": cross_tenant_dropped,
        "snapshot_sha256": snapshot_sha256,
        "propagation_ms": propagation_ms,
        "sla_under_40ms": propagation_ms < 40.0,
    }
