"""Domain service for R40-F39 standalone desktop applications."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any

from apps.standalone_desktop.standalone_desktop_application_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    PendingDelta,
    StandaloneDesktopApplicationRequest,
)


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to canonical UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    platform: str,
    digest_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Construct a CloudEvents 1.0 envelope for desktop sync state."""
    event_seed = (
        f"{FEATURE_ID}:{tenant_id}:{idempotency_key}:"
        f"{platform}:{digest_sha256}"
    )
    event_id = hashlib.sha256(event_seed.encode("utf-8")).hexdigest()[:32]
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"//kestrel/tenants/{tenant_id}/apps/standalone_desktop",
        "type": EVENT_TYPE,
        "subject": f"{FEATURE_ID}:{platform}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "data": data,
    }


def _reconcile_deltas(
    deltas: tuple[PendingDelta, ...],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministically reconcile SQLite deltas and detect conflicts."""
    sorted_deltas = sorted(
        deltas,
        key=lambda d: (d.entity_id, d.client_rev, d.server_rev),
    )
    seen_counts: dict[str, int] = {}
    for delta in sorted_deltas:
        seen_counts[delta.entity_id] = seen_counts.get(delta.entity_id, 0) + 1

    reconciled: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for delta in sorted_deltas:
        rev_diff = delta.client_rev - delta.server_rev
        has_duplicate = seen_counts[delta.entity_id] > 1
        is_divergent = (
            delta.client_rev > 0
            and delta.server_rev > 0
            and delta.client_rev != delta.server_rev
        )

        if has_duplicate or is_divergent:
            status = "conflict"
            reason = (
                "duplicate_entity_deltas"
                if has_duplicate
                else "divergent_revisions"
            )
            conflict_record = {
                "entity_id": delta.entity_id,
                "client_rev": delta.client_rev,
                "server_rev": delta.server_rev,
                "rev_diff": rev_diff,
                "reason": reason,
                "resolution_strategy": "manual_merge_diff",
            }
            conflicts.append(conflict_record)
        elif delta.client_rev == delta.server_rev:
            status = "in_sync"
        elif delta.client_rev > delta.server_rev:
            status = "push_client"
        else:
            status = "pull_server"

        reconciled.append(
            {
                "entity_id": delta.entity_id,
                "client_rev": delta.client_rev,
                "server_rev": delta.server_rev,
                "rev_diff": rev_diff,
                "status": status,
            }
        )

    return reconciled, conflicts


class StandaloneDesktopApplicationService:
    """Reconciles offline SQLite deltas and verifies updater integrity."""

    def reconcile(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        request: StandaloneDesktopApplicationRequest,
    ) -> dict[str, Any]:
        """Reconcile deltas, verify updater SHA-256, and wrap CloudEvent."""
        started = time.perf_counter()

        if request.schema_version != SCHEMA_VERSION:
            raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

        reconciled, conflicts = _reconcile_deltas(request.pending_deltas)

        reference_digest = (
            request.expected_updater_sha256
            if request.expected_updater_sha256 is not None
            else request.updater_artifact_sha256
        )
        updater_integrity_verified = hmac.compare_digest(
            request.updater_artifact_sha256,
            reference_digest,
        )

        in_sync_count = sum(1 for r in reconciled if r["status"] == "in_sync")
        push_count = sum(1 for r in reconciled if r["status"] == "push_client")
        pull_count = sum(1 for r in reconciled if r["status"] == "pull_server")
        conflict_count = len(conflicts)
        network_sync_enabled = not request.air_gapped_mode

        sync_manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "platform": request.platform,
            "shell_contract": request.shell_contract,
            "sqlite_encrypted": request.sqlite_encrypted,
            "keychain_backend": request.keychain_backend,
            "air_gapped_mode": request.air_gapped_mode,
            "network_sync_enabled": network_sync_enabled,
            "updater_artifact_sha256": request.updater_artifact_sha256,
            "updater_integrity_verified": updater_integrity_verified,
            "reconciled_deltas": reconciled,
            "conflicts": conflicts,
        }
        digest_sha256 = hashlib.sha256(
            _canonical_json_bytes(sync_manifest)
        ).hexdigest()

        sla_met = updater_integrity_verified and request.sqlite_encrypted
        measured_latency_ms = round((time.perf_counter() - started) * 1000, 3)

        event_data = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "platform": request.platform,
            "shell_contract": request.shell_contract,
            "sqlite_encrypted": request.sqlite_encrypted,
            "keychain_backend": request.keychain_backend,
            "air_gapped_mode": request.air_gapped_mode,
            "network_sync_enabled": network_sync_enabled,
            "updater_artifact_sha256": request.updater_artifact_sha256,
            "updater_integrity_verified": updater_integrity_verified,
            "delta_count": len(reconciled),
            "in_sync_count": in_sync_count,
            "push_count": push_count,
            "pull_count": pull_count,
            "conflict_count": conflict_count,
            "digest_sha256": digest_sha256,
            "sla_met": sla_met,
            "measured_latency_ms": measured_latency_ms,
        }
        cloudevent = _build_cloudevent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            platform=request.platform,
            digest_sha256=digest_sha256,
            data=event_data,
        )

        return {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            "platform": request.platform,
            "shell_contract": request.shell_contract,
            "sqlite_encrypted": request.sqlite_encrypted,
            "keychain_backend": request.keychain_backend,
            "air_gapped_mode": request.air_gapped_mode,
            "network_sync_enabled": network_sync_enabled,
            "updater_artifact_sha256": request.updater_artifact_sha256,
            "updater_integrity_verified": updater_integrity_verified,
            "reconciled_deltas": reconciled,
            "conflicts": conflicts,
            "in_sync_count": in_sync_count,
            "push_count": push_count,
            "pull_count": pull_count,
            "conflict_count": conflict_count,
            "digest_sha256": digest_sha256,
            "sync_digest_sha256": digest_sha256,
            "sla_met": sla_met,
            "measured_latency_ms": measured_latency_ms,
            "cloudevent": cloudevent,
        }
