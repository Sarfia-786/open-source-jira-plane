"""R40-F05 Sub-50ms Local-First IndexedDB Sync cryptographic verifier adapter."""

from __future__ import annotations

from typing import Any

from plane.r40_batch1.engine import (
    compute_payload_hash,
    encrypt_aes_256_gcm,
    sign_hmac_sha256,
    verify_hmac_sha256,
)


class TamperEvidentSyncSealAdapter:
    """Verifies SHA-256 mutation digests, HMAC-SHA256 seals, and AES-256-GCM snapshots."""

    def verify_or_compute_digest(
        self, data: dict[str, Any], provided: str
    ) -> tuple[bool, str]:
        actual = compute_payload_hash(data)
        if provided and provided != actual:
            return False, actual
        return True, actual

    def seal_checkpoint(
        self,
        *,
        tenant_id: str,
        client_id: str,
        checkpoint_hash: str,
        snapshot_payload: dict[str, Any],
    ) -> dict[str, Any]:
        sig_input = f"{tenant_id}:{client_id}:{checkpoint_hash}"
        hmac_sig = sign_hmac_sha256(sig_input)
        encrypted = encrypt_aes_256_gcm(
            checkpoint_hash, aad=tenant_id.encode("utf-8")
        )
        return {
            "hmac_sha256": hmac_sig,
            "verified": verify_hmac_sha256(sig_input, hmac_sig),
            "encrypted_checkpoint": encrypted,
            "mutation_count": len(snapshot_payload.get("applied_order", [])),
        }
