"""Shared Layer 2 cryptographic, resilience, rate-limit & DAG primitives.

- Real cryptography ONLY: SHA-256, HMAC-SHA256, AES-256-GCM, hmac.compare_digest.
- Per-tenant sliding-window circuit breaker (5 fails / 30s) — never global.
- Per-tenant adaptive token-bucket rate limiter (429).
- Kahn's topological sort DAG cycle validator.
- CloudEvents 1.0 builder & SSE wire formatter.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from plane.core_auth.guard import get_validated_signing_secret
from plane.r40_batch1.resilience import (
    PerTenantCircuitBreakerRegistry as PerTenantCircuitBreakerRegistry,
)
from plane.r40_batch1.resilience import (
    PerTenantTokenBucketLimiter as PerTenantTokenBucketLimiter,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")


def sha256_hex(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def compute_payload_hash(payload: dict[str, Any]) -> str:
    return sha256_hex(canonical_json_bytes(payload))


def compute_chained_checksum(
    *,
    prev_checksum: str,
    tenant_id: str,
    idempotency_key: str,
    status: str,
    payload_hash: str,
    step_index: int,
) -> str:
    material = (
        f"{prev_checksum}|{tenant_id}|{idempotency_key}|"
        f"{status}|{payload_hash}|{step_index}"
    )
    return sha256_hex(material)


def sign_hmac_sha256(
    message: bytes | str, *, signing_secret: Optional[str] = None
) -> str:
    key = get_validated_signing_secret(signing_secret)
    raw = message.encode("utf-8") if isinstance(message, str) else message
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def verify_hmac_sha256(
    message: bytes | str,
    provided_hex: str,
    *,
    signing_secret: Optional[str] = None,
) -> bool:
    expected = sign_hmac_sha256(message, signing_secret=signing_secret)
    return hmac.compare_digest(expected, str(provided_hex or ""))


def encrypt_aes_256_gcm(
    plaintext: bytes | str,
    *,
    aad: bytes = b"",
    signing_secret: Optional[str] = None,
) -> dict[str, str]:
    """Encrypt payload using AES-256-GCM with 32-byte SHA-256 derived key."""
    key = hashlib.sha256(get_validated_signing_secret(signing_secret)).digest()
    nonce = os.urandom(12)
    raw = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    ct = AESGCM(key).encrypt(nonce, raw, aad)
    return {
        "alg": "AES-256-GCM",
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ct).decode("ascii"),
    }


def decrypt_aes_256_gcm(
    envelope: dict[str, str],
    *,
    aad: bytes = b"",
    signing_secret: Optional[str] = None,
) -> bytes:
    """Decrypt AES-256-GCM envelope."""
    key = hashlib.sha256(get_validated_signing_secret(signing_secret)).digest()
    nonce = base64.b64decode(envelope["nonce"])
    ct = base64.b64decode(envelope["ciphertext"])
    return AESGCM(key).decrypt(nonce, ct, aad)


def validate_dag_kahn(
    nodes: Sequence[dict[str, Any]],
    *,
    max_nodes: int = 256,
    max_depth: int = 32,
) -> dict[str, Any]:
    """Kahn's topological sort validating acyclicity, node cap, and depth cap."""
    if not nodes or len(nodes) > max_nodes:
        raise ValueError(
            f"DAG must contain between 1 and {max_nodes} nodes (got {len(nodes)})."
        )
    node_ids: list[str] = []
    seen: set[str] = set()
    deps_map: dict[str, list[str]] = {}
    for n in nodes:
        if not isinstance(n, dict) or not isinstance(n.get("node_id", ""), str):
            raise ValueError("A DAG node must have a string node_id")
        nid = n.get("node_id", "").strip()
        if not nid:
            raise ValueError("Every DAG node requires a non-empty node_id.")
        if nid in seen:
            raise ValueError(f"Duplicate DAG node_id: {nid}")
        seen.add(nid)
        node_ids.append(nid)
        deps = n.get("depends_on", [])
        if (
            not isinstance(deps, (list, tuple))
            or len(deps) > len(nodes)
            or not all(isinstance(dep, str) and dep.strip() for dep in deps)
        ):
            raise ValueError("Expected a list of dependency identifiers")
        deps_map[nid] = [dep.strip() for dep in deps]
        if len(set(deps_map[nid])) != len(deps):
            raise ValueError("Duplicate dependency")

    indegree: dict[str, int] = {nid: 0 for nid in node_ids}
    children: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for nid, deps in deps_map.items():
        for dep in deps:
            if dep == nid:
                raise ValueError(f"Self-loop detected on node '{nid}'.")
            if dep not in seen:
                raise ValueError(f"Node '{nid}' depends on unknown node '{dep}'.")
            indegree[nid] += 1
            children[dep].append(nid)

    frontier = sorted(nid for nid, deg in indegree.items() if deg == 0)
    order: list[str] = []
    layers: list[list[str]] = []
    while frontier:
        layers.append(list(frontier))
        if len(layers) > max_depth:
            raise ValueError(f"DAG depth exceeds limit of {max_depth}.")
        next_frontier: list[str] = []
        for cur in frontier:
            order.append(cur)
            for child in sorted(children[cur]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    next_frontier.append(child)
        frontier = sorted(next_frontier)

    if len(order) != len(node_ids):
        raise ValueError("Cycle detected in DAG; cyclic graphs are rejected.")

    return {
        "execution_order": order,
        "layers": layers,
        "node_count": len(node_ids),
        "depth": len(layers),
    }


def build_cloud_event(
    *,
    event_type: str,
    source: str,
    subject: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    return {
        "specversion": "1.0",
        "id": str(uuid.uuid4()),
        "source": source,
        "type": event_type,
        "time": utc_now_iso(),
        "datacontenttype": "application/json",
        "subject": subject,
        "data": data,
    }


def format_sse_frame(
    event_name: str, data: dict[str, Any], event_id: Optional[str] = None
) -> str:
    for value in (event_name, event_id):
        if value is not None and (
            not isinstance(value, str) or any(char in value for char in "\0\r\n")
        ):
            raise ValueError("SSE metadata must be a single line")
    if not event_name:
        raise ValueError("An event name is required")
    lines: list[str] = []
    if event_id:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event_name}")
    lines.append(f"data: {json.dumps(data, separators=(',', ':'))}")
    return "\n".join(lines) + "\n\n"
