"""Streaming backpressure adapter and tenant read-cache for R22 ReBAC."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from core.r22.r22_fine_grained_rebac_permissions_schema import (
    DEFAULT_BATCH_LIMIT,
    MAX_BATCH_CHECKS,
    PermissionCheck,
)

READ_CACHE_TTL_SECONDS: float = 60.0
DEFAULT_MAX_ENTRIES_PER_TENANT: int = 2048
MIN_WINDOW_SIZE: int = 1
DEFAULT_LOW_WATERMARK_MS: float = 5.0
DEFAULT_HIGH_WATERMARK_MS: float = 25.0


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    """Memoized read-cache entry with monotonic expiration timestamp."""

    decision: dict[str, Any]
    expires_at: float


@dataclass(frozen=True, slots=True)
class PipelineBatchResult:
    """Result envelope produced by ReBACBackpressurePipeline."""

    decisions: tuple[dict[str, Any], ...]
    result_digest: str
    chunks_processed: int
    final_window_size: int
    cache_hits: int
    cache_misses: int
    cache_hit_ratio: float


class TenantReadCache:
    """Thread-safe per-tenant TTL read-cache ([SES-1] 60s) with fail-closed
    write invalidation.
    """

    def __init__(
        self,
        ttl_seconds: float = READ_CACHE_TTL_SECONDS,
        max_entries_per_tenant: int = DEFAULT_MAX_ENTRIES_PER_TENANT,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive.")
        if max_entries_per_tenant < 1:
            raise ValueError("max_entries_per_tenant must be >= 1.")
        self._ttl_seconds = float(ttl_seconds)
        self._max_entries = max_entries_per_tenant
        self._clock = clock
        self._lock = threading.RLock()
        self._store: dict[str, OrderedDict[str, _CacheEntry]] = {}

    @property
    def ttl_seconds(self) -> float:
        """Configured read-cache TTL in seconds."""
        return self._ttl_seconds

    def get(self, tenant_id: str, cache_key: str) -> dict[str, Any] | None:
        """Fetch a cached decision for tenant if present and unexpired."""
        now = self._clock()
        with self._lock:
            bucket = self._store.get(tenant_id)
            if bucket is None:
                return None
            entry = bucket.get(cache_key)
            if entry is None:
                return None
            if now >= entry.expires_at:
                del bucket[cache_key]
                return None
            bucket.move_to_end(cache_key)
            return dict(entry.decision)

    def put(
        self,
        tenant_id: str,
        cache_key: str,
        decision: dict[str, Any],
    ) -> None:
        """Store a decision in the tenant's bounded LRU/TTL bucket."""
        now = self._clock()
        expires_at = now + self._ttl_seconds
        frozen_copy = dict(decision)
        if "matched_path" in frozen_copy and isinstance(
            frozen_copy["matched_path"], list
        ):
            frozen_copy["matched_path"] = list(frozen_copy["matched_path"])

        with self._lock:
            bucket = self._store.setdefault(tenant_id, OrderedDict())
            bucket[cache_key] = _CacheEntry(
                decision=frozen_copy,
                expires_at=expires_at,
            )
            bucket.move_to_end(cache_key)
            self._evict_locked(bucket, now)

    def invalidate_tenant(self, tenant_id: str) -> int:
        """Fail-closed invalidation: purge all cached entries for a tenant."""
        with self._lock:
            bucket = self._store.pop(tenant_id, None)
            return len(bucket) if bucket is not None else 0

    def clear_all(self) -> None:
        """Clear all cached entries across all tenants."""
        with self._lock:
            self._store.clear()

    def _evict_locked(
        self,
        bucket: OrderedDict[str, _CacheEntry],
        now: float,
    ) -> None:
        expired_keys = [
            key for key, item in bucket.items() if now >= item.expires_at
        ]
        for key in expired_keys:
            del bucket[key]
        while len(bucket) > self._max_entries:
            bucket.popitem(last=False)


class ReBACBackpressurePipeline:
    """Zero-copy streaming batch processor with adaptive backpressure window,
    deterministic SHA-256 digesting, and 60s [SES-1] per-tenant read-cache.
    """

    def __init__(
        self,
        cache: TenantReadCache | None = None,
        low_watermark_ms: float = DEFAULT_LOW_WATERMARK_MS,
        high_watermark_ms: float = DEFAULT_HIGH_WATERMARK_MS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cache = (
            cache if cache is not None else TenantReadCache(clock=clock)
        )
        self._low_watermark_ms = max(0.1, float(low_watermark_ms))
        self._high_watermark_ms = max(
            self._low_watermark_ms,
            float(high_watermark_ms),
        )
        self._clock = clock

    @property
    def cache(self) -> TenantReadCache:
        """Return the underlying per-tenant read-cache."""
        return self._cache

    def invalidate_on_write(self, tenant_id: str) -> int:
        """Fail-closed write hook: immediately invalidate tenant read-cache."""
        return self._cache.invalidate_tenant(tenant_id)

    def execute_write(
        self,
        tenant_id: str,
        write_fn: Callable[[], Any],
    ) -> Any:
        """Execute a mutating write fail-closed by invalidating tenant cache
        both before and after the write, even if the write raises.
        """
        self._cache.invalidate_tenant(tenant_id)
        try:
            return write_fn()
        finally:
            self._cache.invalidate_tenant(tenant_id)

    @staticmethod
    def _build_cache_key(
        tenant_id: str,
        namespace: str,
        graph_digest: str,
        check: PermissionCheck,
    ) -> str:
        raw = (
            f"{tenant_id}|{namespace}|{graph_digest}|"
            f"{check.object_type}|{check.object_id}|"
            f"{check.permission}|{check.subject_id}"
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def _adapt_window(
        self,
        current_window: int,
        max_window: int,
        elapsed_ms: float,
    ) -> int:
        if elapsed_ms > self._high_watermark_ms:
            return max(MIN_WINDOW_SIZE, current_window // 2)
        if elapsed_ms < self._low_watermark_ms and current_window < max_window:
            step = max(1, current_window // 2)
            return min(max_window, current_window + step)
        return current_window

    def process_checks(
        self,
        tenant_id: str,
        namespace: str,
        graph_digest: str,
        checks: Sequence[PermissionCheck],
        evaluator: Callable[[PermissionCheck], dict[str, Any]],
        batch_limit: int = DEFAULT_BATCH_LIMIT,
        invalidate_cache: bool = False,
    ) -> PipelineBatchResult:
        """Process permission checks in zero-copy bounded index windows."""
        if invalidate_cache:
            self._cache.invalidate_tenant(tenant_id)

        bounded_limit = max(
            MIN_WINDOW_SIZE,
            min(batch_limit, MAX_BATCH_CHECKS),
        )
        total = len(checks)
        digest_state = hashlib.sha256()

        if total == 0:
            return PipelineBatchResult(
                decisions=(),
                result_digest=digest_state.hexdigest(),
                chunks_processed=0,
                final_window_size=bounded_limit,
                cache_hits=0,
                cache_misses=0,
                cache_hit_ratio=0.0,
            )

        decisions: list[dict[str, Any]] = []
        window_size = min(bounded_limit, total)
        cursor = 0
        chunks_processed = 0
        cache_hits = 0
        cache_misses = 0

        while cursor < total:
            end = min(cursor + window_size, total)
            chunk_start = self._clock()

            for idx in range(cursor, end):
                check = checks[idx]
                cache_key = self._build_cache_key(
                    tenant_id=tenant_id,
                    namespace=namespace,
                    graph_digest=graph_digest,
                    check=check,
                )
                cached = self._cache.get(tenant_id, cache_key)
                if cached is not None:
                    cache_hits += 1
                    decision = cached
                else:
                    cache_misses += 1
                    decision = evaluator(check)
                    self._cache.put(tenant_id, cache_key, decision)

                decisions.append(decision)
                encoded = json.dumps(
                    decision,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
                digest_state.update(encoded)
                digest_state.update(b"\n")

            elapsed_ms = (self._clock() - chunk_start) * 1000.0
            chunks_processed += 1
            cursor = end
            if cursor < total:
                window_size = self._adapt_window(
                    current_window=window_size,
                    max_window=bounded_limit,
                    elapsed_ms=elapsed_ms,
                )

        hit_ratio = round(cache_hits / total, 6)
        return PipelineBatchResult(
            decisions=tuple(decisions),
            result_digest=digest_state.hexdigest(),
            chunks_processed=chunks_processed,
            final_window_size=window_size,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            cache_hit_ratio=hit_ratio,
        )
