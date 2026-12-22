"""Domain service for R40-F34 offline-first PWA and push alerts."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from mobile.pwa.offline_first_responsive_pwa_push_alerts_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_LIGHTHOUSE_SCORE,
    OfflineFirstPwaRequest,
    QueuedMutation,
)


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to canonical UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _deduplicate_mutations(
    mutations: tuple[QueuedMutation, ...],
) -> tuple[list[QueuedMutation], int]:
    """Order mutations by seq and drop duplicate (entity_id, seq) pairs."""
    ordered = sorted(
        mutations,
        key=lambda item: (item.seq, item.entity_id, item.op),
    )
    seen: set[tuple[str, int]] = set()
    deduped: list[QueuedMutation] = []
    dropped = 0
    for mutation in ordered:
        key = (mutation.entity_id, mutation.seq)
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        deduped.append(mutation)
    return deduped, dropped


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    device_id: str,
    queue_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Construct a CloudEvents 1.0 envelope for the PWA sync result."""
    event_id_seed = f"{FEATURE_ID}:{tenant_id}:{device_id}:{queue_sha256}"
    event_id = hashlib.sha256(event_id_seed.encode("utf-8")).hexdigest()[:32]
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"//kestrel/tenants/{tenant_id}/mobile/pwa",
        "type": EVENT_TYPE,
        "subject": f"{FEATURE_ID}:{device_id}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "data": data,
    }


class OfflineFirstPwaService:
    """Orders/deduplicates offline mutations and builds push alert digests."""

    def sync_device(
        self,
        tenant_id: str,
        actor_id: str,
        request: OfflineFirstPwaRequest,
    ) -> dict[str, Any]:
        """Process queued mutations, compute SHA-256 digests, and check SLA."""
        deduped, dropped_count = _deduplicate_mutations(
            request.queued_mutations
        )
        next_cursor = request.sync_cursor + len(deduped)
        sla_met = request.lighthouse_pwa_score >= SLA_LIGHTHOUSE_SCORE

        queue_payload = {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "device_id": request.device_id,
            "sync_cursor": request.sync_cursor,
            "next_cursor": next_cursor,
            "mutations": [item.to_dict() for item in deduped],
        }
        queue_sha256 = hashlib.sha256(
            _canonical_json_bytes(queue_payload)
        ).hexdigest()

        push_payload = {
            "device_id": request.device_id,
            "push_enabled": request.push_enabled,
            "sync_cursor": request.sync_cursor,
            "next_cursor": next_cursor,
            "mutation_count": len(deduped),
            "queue_sha256": queue_sha256,
        }
        push_alert_sha256 = hashlib.sha256(
            _canonical_json_bytes(push_payload)
        ).hexdigest()

        summary_data = {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "device_id": request.device_id,
            "sync_cursor": request.sync_cursor,
            "next_cursor": next_cursor,
            "deduped_mutation_count": len(deduped),
            "duplicate_dropped_count": dropped_count,
            "push_enabled": request.push_enabled,
            "lighthouse_pwa_score": request.lighthouse_pwa_score,
            "queue_sha256": queue_sha256,
            "push_alert_sha256": push_alert_sha256,
            "sla_met": sla_met,
        }
        cloudevent = _build_cloudevent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            device_id=request.device_id,
            queue_sha256=queue_sha256,
            data=summary_data,
        )

        return {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "event_type": EVENT_TYPE,
            "device_id": request.device_id,
            "sync_cursor": request.sync_cursor,
            "next_cursor": next_cursor,
            "deduped_mutation_count": len(deduped),
            "duplicate_dropped_count": dropped_count,
            "push_enabled": request.push_enabled,
            "lighthouse_pwa_score": request.lighthouse_pwa_score,
            "queue_sha256": queue_sha256,
            "push_alert_sha256": push_alert_sha256,
            "sla_met": sla_met,
            "cloudevent": cloudevent,
        }
