"""R40-F05 Sub-50ms Local-First IndexedDB Sync schema & validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.sub_50ms_local_first_indexeddb_sync.v1"
ENDPOINT_PATH = (
    "/api/v2/open_source_jira_plane/sub-50ms-local-first-indexeddb-sync"
)
ENTITY_TABLE = "open_source_jira_plane_core_f05_state_f05"
MAX_MUTATIONS = 512


class F05ValidationError(ValueError):
    def __init__(self, message: str, code: str = "R40_F05_SCHEMA_INVALID"):
        super().__init__(message)
        self.code = code
        self.http_status = 400


@dataclass(frozen=True)
class IndexedDBMutation:
    mutation_id: str
    store_name: str
    record_key: str
    op: str
    lamport_clock: int
    payload_digest: str
    depends_on: tuple[str, ...] = ()
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LocalSyncRequest:
    schema_version: str
    client_id: str
    base_checkpoint: str
    mutations: tuple[IndexedDBMutation, ...]


def validate_f05_payload(payload: dict[str, Any]) -> LocalSyncRequest:
    if not isinstance(payload, dict):
        raise F05ValidationError("Payload must be a JSON object.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise F05ValidationError(f"schema_version must be '{SCHEMA_VERSION}'.")
    client_id = str(payload.get("client_id") or "").strip()
    if not client_id or len(client_id) > 128:
        raise F05ValidationError("client_id must be 1..128 characters.")
    base_cp = str(payload.get("base_checkpoint") or "genesis").strip()
    raw_muts = payload.get("mutations")
    if not isinstance(raw_muts, list) or not (
        1 <= len(raw_muts) <= MAX_MUTATIONS
    ):
        raise F05ValidationError(
            f"mutations must be a list of 1..{MAX_MUTATIONS} items."
        )
    muts: list[IndexedDBMutation] = []
    for item in raw_muts:
        if not isinstance(item, dict):
            raise F05ValidationError("Each mutation must be an object.")
        mid = str(item.get("mutation_id") or "").strip()
        store = str(item.get("store_name") or "").strip()
        rkey = str(item.get("record_key") or "").strip()
        op = str(item.get("op") or "").strip().lower()
        if not mid or not store or not rkey:
            raise F05ValidationError(
                "mutation_id, store_name, and record_key are required."
            )
        if op not in ("put", "patch", "delete"):
            raise F05ValidationError(f"Unsupported mutation op: {op}")
        clock = item.get("lamport_clock", 1)
        if isinstance(clock, bool) or not isinstance(clock, int) or clock < 0:
            raise F05ValidationError(
                "lamport_clock must be a non-negative int."
            )
        p_digest = str(item.get("payload_digest") or "").strip()
        deps = tuple(str(d).strip() for d in (item.get("depends_on") or []))
        data = item.get("data") or {}
        if not isinstance(data, dict):
            raise F05ValidationError("mutation data must be an object.")
        muts.append(
            IndexedDBMutation(
                mutation_id=mid,
                store_name=store,
                record_key=rkey,
                op=op,
                lamport_clock=clock,
                payload_digest=p_digest,
                depends_on=deps,
                data=data,
            )
        )
    return LocalSyncRequest(
        schema_version=SCHEMA_VERSION,
        client_id=client_id,
        base_checkpoint=base_cp,
        mutations=tuple(muts),
    )
