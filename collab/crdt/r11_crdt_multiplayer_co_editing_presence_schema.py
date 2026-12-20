"""Schema constants and strict validation for R40-F22 CRDT presence."""

from __future__ import annotations

from typing import Any

FEATURE_ID = "R40-F22"
SCHEMA_VERSION = "contracts.collab.yjs.ws.v1"
EVENT_TYPE = "com.kestrel.r40." "r11_crdt_multiplayer_co_editing_presence.v1"
ENTITY_TABLE = "open_source_jira_plane_collab_crdt_snapshots_f22"


def _validate_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_int(value: Any, field_name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    return value


def validate_crdt_presence_request(
    *,
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
) -> dict[str, Any]:
    """Validate and normalize R40-F22 CRDT presence input parameters."""
    norm_tenant = _validate_non_empty_str(tenant_id, "tenant_id")
    norm_idem = _validate_non_empty_str(idempotency_key, "idempotency_key")
    norm_version = _validate_int(version, "version", 1)

    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    document_id = _validate_non_empty_str(
        payload.get("document_id"), "document_id"
    )

    raw_base_sv = payload.get("base_state_vector", {})
    if not isinstance(raw_base_sv, dict):
        raise ValueError("base_state_vector must be a dict")

    base_state_vector: dict[str, int] = {}
    for client_id, clock in raw_base_sv.items():
        norm_client = _validate_non_empty_str(
            client_id, "base_state_vector key"
        )
        norm_clock = _validate_int(
            clock, f"base_state_vector[{norm_client}]", 0
        )
        base_state_vector[norm_client] = norm_clock

    raw_edits = payload.get("edits")
    if not isinstance(raw_edits, list) or not raw_edits:
        raise ValueError("edits must be a non-empty list of dicts")

    edits: list[dict[str, Any]] = []
    for idx, edit in enumerate(raw_edits):
        if not isinstance(edit, dict):
            raise ValueError(f"edits[{idx}] must be a dict")
        client_id = _validate_non_empty_str(
            edit.get("client_id"), f"edits[{idx}].client_id"
        )
        clock = _validate_int(edit.get("clock"), f"edits[{idx}].clock", 1)
        op = _validate_non_empty_str(edit.get("op"), f"edits[{idx}].op")
        item: dict[str, Any] = {
            "client_id": client_id,
            "clock": clock,
            "op": op,
        }
        if "tenant_id" in edit and edit["tenant_id"] is not None:
            item["tenant_id"] = _validate_non_empty_str(
                edit["tenant_id"], f"edits[{idx}].tenant_id"
            )
        edits.append(item)

    raw_presence = payload.get("presence", [])
    if not isinstance(raw_presence, list):
        raise ValueError("presence must be a list of dicts")

    presence: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_presence):
        if not isinstance(entry, dict):
            raise ValueError(f"presence[{idx}] must be a dict")
        actor_id = _validate_non_empty_str(
            entry.get("actor_id"), f"presence[{idx}].actor_id"
        )
        cursor_offset = _validate_int(
            entry.get("cursor_offset"),
            f"presence[{idx}].cursor_offset",
            0,
        )
        pres_item: dict[str, Any] = {
            "actor_id": actor_id,
            "cursor_offset": cursor_offset,
        }
        if "tenant_id" in entry and entry["tenant_id"] is not None:
            pres_item["tenant_id"] = _validate_non_empty_str(
                entry["tenant_id"], f"presence[{idx}].tenant_id"
            )
        presence.append(pres_item)

    return {
        "tenant_id": norm_tenant,
        "idempotency_key": norm_idem,
        "version": norm_version,
        "document_id": document_id,
        "base_state_vector": base_state_vector,
        "edits": edits,
        "presence": presence,
    }
