"""Exercise worker isolation and atomicity against Redis, not a process-local fake."""

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from plane.r40_batch1.engine import (
    PerTenantCircuitBreakerRegistry,
    PerTenantTokenBucketLimiter,
)
from redis import Redis
from redis.exceptions import ConnectionError


@pytest.fixture
def namespace():
    return f"test:{uuid.uuid4().hex}"


@pytest.fixture
def redis_clients():
    url = os.environ["PLANE_FOUNDATION_REDIS_URL"]
    with Redis.from_url(url, socket_connect_timeout=1) as first:
        with Redis.from_url(url, socket_connect_timeout=1) as second:
            assert first.ping()
            assert second.ping()
            yield first, second


def test_shared_bucket_is_atomic_but_other_scopes_are_independent(
    redis_clients, namespace
):
    config = dict(capacity=8, refill_per_second=0.01, namespace=namespace)
    workers = [
        PerTenantTokenBucketLimiter(client=client, **config) for client in redis_clients
    ]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda i: workers[i % 2].allow("a", "feature"), range(32))
        )
    assert sum(allowed for allowed, _ in results) == 8
    assert workers[0].allow("b", "feature") == (True, 7)
    assert workers[1].allow("a", "other") == (True, 7)
    workers[0].reset("a", "feature")
    assert workers[1].allow("a", "feature", cost=8) == (True, 0)
    with pytest.raises(ValueError):
        workers[0].allow("a", "feature", cost=0)


def test_shared_breaker_opens_expires_and_recovers_without_cross_tenant_effects(
    redis_clients, namespace
):
    config = dict(failure_threshold=2, window_seconds=1, namespace=namespace)
    first, second = [
        PerTenantCircuitBreakerRegistry(client=client, **config)
        for client in redis_clients
    ]
    assert first.record_failure("a") is False
    assert second.status("a")["recent_failures"] == 1
    assert second.record_failure("a") is True
    assert first.is_open("a") is True
    assert second.is_open("b") is False
    second.record_success("a")
    assert first.status("a")["recent_failures"] == 0
    assert first.record_failure("a") is False
    assert second.record_failure("a") is True
    deadline = time.monotonic() + 4
    while first.is_open("a") and time.monotonic() < deadline:
        time.sleep(0.01)
    assert first.is_open("a") is False
    assert first.record_failure("a") is False


def test_redis_disconnect_does_not_assign_a_local_allowance(namespace, tmp_path):
    with Redis(
        unix_socket_path=str(tmp_path / "no-server"), socket_connect_timeout=0.1
    ) as client:
        limiter = PerTenantTokenBucketLimiter(client=client, namespace=namespace)
        with pytest.raises(ConnectionError):
            limiter.allow("a", "feature")
