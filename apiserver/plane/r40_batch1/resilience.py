"""Atomic Redis-backed R40 resilience state scoped to a tenant."""

import hashlib
import json
import math
import uuid

from django_redis import get_redis_connection

_BUCKET = """
local time = redis.call('TIME')
local now = time[1] * 1000 + math.floor(time[2] / 1000)
local capacity, refill, cost = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
local last = redis.call('HMGET', KEYS[1], 'tokens', 'updated')
local tokens = tonumber(last[1]) or capacity
local updated = tonumber(last[2]) or now
tokens = math.min(capacity, tokens + math.max(0, now - updated) * refill / 1000)
local allowed, remaining = 0, 0
if tokens >= cost then
    tokens = tokens - cost
    allowed, remaining = 1, math.floor(tokens)
end
redis.call('HSET', KEYS[1], 'tokens', tostring(tokens), 'updated', math.max(now, updated))
redis.call('PEXPIRE', KEYS[1], ARGV[4])
return {allowed, remaining}
"""

_BREAKER = """
local time = redis.call('TIME')
local now = time[1] * 1000 + math.floor(time[2] / 1000)
local window = tonumber(ARGV[1])
local threshold, mode = tonumber(ARGV[2]), ARGV[3]
local opened = redis.call('EXISTS', KEYS[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if mode == 'failure' and opened == 0 then
    redis.call('ZADD', KEYS[1], now, ARGV[4])
    redis.call('PEXPIRE', KEYS[1], window)
end
local count = redis.call('ZCARD', KEYS[1])
if mode == 'failure' and opened == 0 and count >= threshold then
    redis.call('SET', KEYS[2], '1', 'PX', window)
    opened = 1
end
return {opened, count}
"""


def _connection(client):
    return client if client is not None else get_redis_connection(write=True)


def _scope(*parts):
    if any(not isinstance(part, str) or not part.strip() for part in parts):
        raise ValueError("Redis state requires non-empty scope identifiers")
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


class PerTenantCircuitBreakerRegistry:
    """Share sliding-window failures across workers using the Redis server clock."""

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        window_seconds: float = 30.0,
        namespace: str = "default",
        client=None,
    ) -> None:
        if (
            not isinstance(failure_threshold, int)
            or failure_threshold < 1
            or not math.isfinite(window_seconds)
            or not 0.001 <= window_seconds <= 86400
        ):
            raise ValueError("Invalid circuit-breaker threshold or window")
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.namespace = namespace
        self._client = client

    def _keys(self, tenant_id):
        scope = _scope(self.namespace, tenant_id)
        root = f"plane:r40:breaker:{{{scope}}}"
        return f"{root}:failures", f"{root}:open"

    def _execute(self, tenant_id, mode):
        return _connection(self._client).eval(
            _BREAKER,
            2,
            *self._keys(tenant_id),
            math.ceil(self.window_seconds * 1000),
            self.failure_threshold,
            mode,
            uuid.uuid4().hex if mode == "failure" else "",
        )

    def is_open(self, tenant_id: str) -> bool:
        opened, _ = self._execute(tenant_id, "status")
        return bool(opened)

    def record_failure(self, tenant_id: str) -> bool:
        opened, _ = self._execute(tenant_id, "failure")
        return bool(opened)

    def record_success(self, tenant_id: str) -> None:
        _connection(self._client).delete(*self._keys(tenant_id))

    def status(self, tenant_id: str) -> dict:
        opened, count = self._execute(tenant_id, "status")
        return {
            "tenant_id": tenant_id,
            "state": "OPEN" if opened else "CLOSED",
            "recent_failures": count,
            "failure_threshold": self.failure_threshold,
            "window_seconds": self.window_seconds,
        }


class PerTenantTokenBucketLimiter:
    """Charge a single tenant/feature bucket atomically across all workers."""

    def __init__(
        self,
        *,
        capacity: int = 120,
        refill_per_second: float = 10.0,
        namespace: str = "default",
        client=None,
    ) -> None:
        if (
            not isinstance(capacity, int)
            or not 1 <= capacity <= 1_000_000
            or not math.isfinite(refill_per_second)
            or not 0.001 <= refill_per_second <= 1_000_000
        ):
            raise ValueError("Invalid rate-limit capacity or refill rate")
        self.capacity = capacity
        self.refill_per_second = refill_per_second
        self.namespace = namespace
        self._client = client
        self._ttl_ms = math.ceil(capacity / refill_per_second * 1000)

    def _key(self, tenant_id, feature_id):
        return "plane:r40:bucket:" + _scope(self.namespace, tenant_id, feature_id)

    def allow(
        self, tenant_id: str, feature_id: str, cost: float = 1.0
    ) -> tuple[bool, int]:
        if not math.isfinite(cost) or not 0 < cost <= self.capacity:
            raise ValueError("Rate-limit cost must be positive and within capacity")
        allowed, remaining = _connection(self._client).eval(
            _BUCKET,
            1,
            self._key(tenant_id, feature_id),
            self.capacity,
            self.refill_per_second,
            cost,
            self._ttl_ms,
        )
        return bool(allowed), remaining

    def reset(self, tenant_id: str, feature_id: str) -> None:
        _connection(self._client).delete(self._key(tenant_id, feature_id))
