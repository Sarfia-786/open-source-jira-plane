"""Shared Layer 2 cryptographic, resilience, rate-limit & DAG primitives.

- Real cryptography ONLY: SHA-256, HMAC-SHA256, AES-256-GCM, hmac.compare_digest.
- Per-tenant sliding-window circuit breaker (5 fails / 30s) — never global.
- Per-tenant adaptive token-bucket rate limiter (429).
- Kahn's topological sort DAG cycle validator.
- CloudEvents 1.0 builder & SSE wire formatter.
"""

from __future__ import annotations

import base64
import collections
import hashlib
import hmac
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from plane.core_auth.guard import get_validated_signing_secret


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
    raw = (
        plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    )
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
        nid = str(n.get("node_id") or "").strip()
        if not nid:
            raise ValueError("Every DAG node requires a non-empty node_id.")
        if nid in seen:
            raise ValueError(f"Duplicate DAG node_id: {nid}")
        seen.add(nid)
        node_ids.append(nid)
        deps_map[nid] = [str(d).strip() for d in (n.get("depends_on") or [])]

    indegree: dict[str, int] = {nid: 0 for nid in node_ids}
    children: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for nid, deps in deps_map.items():
        for dep in deps:
            if dep == nid:
                raise ValueError(f"Self-loop detected on node '{nid}'.")
            if dep not in seen:
                raise ValueError(
                    f"Node '{nid}' depends on unknown node '{dep}'."
                )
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


class PerTenantCircuitBreakerRegistry:
    """Strictly per-tenant sliding-window circuit breaker (5 fails / 30s)."""

    def __init__(
        self, *, failure_threshold: int = 5, window_seconds: float = 30.0
    ) -> None:
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._failures: dict[str, collections.deque[float]] = {}
        self._opened_at: dict[str, float] = {}

    def _prune(self, tenant_id: str, now: float) -> collections.deque[float]:
        q = self._failures.setdefault(tenant_id, collections.deque())
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def is_open(self, tenant_id: str) -> bool:
        now = time.monotonic()
        with self._lock:
            opened = self._opened_at.get(tenant_id)
            if opened is None:
                return False
            if now - opened >= self.window_seconds:
                self._opened_at.pop(tenant_id, None)
                return False
            return True

    def record_failure(self, tenant_id: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._prune(tenant_id, now)
            q.append(now)
            if len(q) >= self.failure_threshold:
                self._opened_at[tenant_id] = now
                return True
            return False

    def record_success(self, tenant_id: str) -> None:
        with self._lock:
            self._failures.pop(tenant_id, None)
            self._opened_at.pop(tenant_id, None)

    def status(self, tenant_id: str) -> dict[str, Any]:
        is_open = self.is_open(tenant_id)
        with self._lock:
            recent = len(self._prune(tenant_id, time.monotonic()))
        return {
            "tenant_id": tenant_id,
            "state": "OPEN" if is_open else "CLOSED",
            "recent_failures": recent,
            "failure_threshold": self.failure_threshold,
            "window_seconds": self.window_seconds,
        }


class PerTenantTokenBucketLimiter:
    """Per-tenant adaptive token-bucket rate limiter returning 429 on exhaust."""

    def __init__(
        self, *, capacity: int = 120, refill_per_second: float = 10.0
    ) -> None:
        self.capacity = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], tuple[float, float]] = {}

    def allow(
        self, tenant_id: str, feature_id: str, cost: float = 1.0
    ) -> tuple[bool, int]:
        now = time.monotonic()
        key = (tenant_id, feature_id)
        with self._lock:
            tokens, last_ts = self._buckets.get(key, (self.capacity, now))
            elapsed = max(0.0, now - last_ts)
            tokens = min(
                self.capacity, tokens + elapsed * self.refill_per_second
            )
            if tokens < cost:
                self._buckets[key] = (tokens, now)
                return False, 0
            tokens -= cost
            self._buckets[key] = (tokens, now)
            return True, int(tokens)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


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
    lines: list[str] = []
    if event_id:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event_name}")
    lines.append(f"data: {json.dumps(data, separators=(',', ':'))}")
    return "\n".join(lines) + "\n\n"
