"""Service implementation for R40-F65 immutable WORM audit log sink."""

from typing import Any

from .worm_audit_log_schema import (
    COMPACTION_FORMAT,
    FEATURE_ID,
    WormAuditLogResult,
    canonical_json,
    sha256_hex,
    validate_worm_audit_log_payload,
)


def compute_merkle_root(leaves: list[str]) -> str:
    """Compute a binary SHA-256 Merkle root over a non-empty hash list."""
    if not leaves:
        raise ValueError("leaves must be a non-empty list")
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            combined = level[idx] + level[idx + 1]
            next_level.append(sha256_hex(combined))
        level = next_level
    return level[0]


def _require_context_str(value: str, field_name: str) -> str:
    """Ensure context identifier fields are non-empty strings."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def execute_r40_f65(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute R40-F65 hash-chaining, Merkle root, and anomaly checks."""
    clean_tenant = _require_context_str(tenant_id, "tenant_id")
    clean_actor = _require_context_str(actor_id, "actor_id")
    clean_idem = _require_context_str(idempotency_key, "idempotency_key")
    validated = validate_worm_audit_log_payload(payload)

    prev_hash = validated.prev_chain_hash
    chained_entries: list[dict[str, Any]] = []
    entry_hashes: list[str] = []

    for index, event in enumerate(validated.events):
        event_dict = event.to_dict()
        entry_hash = sha256_hex(prev_hash + canonical_json(event_dict))
        chained_entries.append(
            {
                "index": index,
                "prev_hash": prev_hash,
                "entry_hash": entry_hash,
                "event": event_dict,
            }
        )
        entry_hashes.append(entry_hash)
        prev_hash = entry_hash

    head_chain_hash = prev_hash
    merkle_root = compute_merkle_root(entry_hashes)
    worm_compliant = validated.retention_years >= 7
    bulk_edit_anomaly = (
        len(validated.events) >= validated.bulk_anomaly_threshold
    )

    digest_body: dict[str, Any] = {
        "feature_id": FEATURE_ID,
        "tenant_id": clean_tenant,
        "actor_id": clean_actor,
        "idempotency_key": clean_idem,
        "sink_bucket": validated.sink_bucket,
        "retention_years": validated.retention_years,
        "worm_compliant": worm_compliant,
        "chained_entries": chained_entries,
        "head_chain_hash": head_chain_hash,
        "merkle_root": merkle_root,
        "bulk_edit_anomaly": bulk_edit_anomaly,
        "compaction_format": COMPACTION_FORMAT,
    }
    digest_sha256 = sha256_hex(canonical_json(digest_body))

    result = WormAuditLogResult(
        feature_id=FEATURE_ID,
        tenant_id=clean_tenant,
        actor_id=clean_actor,
        idempotency_key=clean_idem,
        sink_bucket=validated.sink_bucket,
        retention_years=validated.retention_years,
        worm_compliant=worm_compliant,
        chained_entries=chained_entries,
        head_chain_hash=head_chain_hash,
        merkle_root=merkle_root,
        bulk_edit_anomaly=bulk_edit_anomaly,
        compaction_format=COMPACTION_FORMAT,
        digest_sha256=digest_sha256,
    )
    return result.to_dict()
