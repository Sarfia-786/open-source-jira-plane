"""Authenticated entry points and atomic PostgreSQL replay protection."""

import hashlib
import json
import logging
import re

from django.core.exceptions import RequestDataTooBig
from django.db import DatabaseError, transaction
from django.views.decorators.http import require_http_methods
from redis.exceptions import RedisError

from plane.core_auth.guard import AuthError, enforce_auth_guard, no_store_json_response
from plane.r40_batch1.engine import compute_payload_hash
from plane.r40_batch1.resilience import PerTenantTokenBucketLimiter

from .models import IdempotencyKey

logger = logging.getLogger(__name__)
limiter = PerTenantTokenBucketLimiter(namespace="isolated")
MAX_BYTES = 256 * 1024


class FeatureError(Exception):
    """An expected, public error. Raising rolls back the entire mutation."""

    def __init__(self, code, status=400):
        super().__init__(code)
        self.code = code
        self.status = status


def execute(handler, principal, method, payload):
    response = handler(principal=principal, method=method, payload=payload)
    if (
        not isinstance(response, dict)
        or len(json.dumps(response, allow_nan=False)) > MAX_BYTES
    ):
        raise ValueError("Feature response must be a bounded JSON object")
    return response


@transaction.atomic
def mutate(feature, handler, principal, key, payload):
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", key):
        raise FeatureError("INVALID_IDEMPOTENCY_KEY")
    fingerprint = compute_payload_hash(
        {
            "feature": feature,
            "actor": principal.actor_id,
            "roles": sorted(principal.roles),
            "payload": payload,
        }
    )
    # Concurrent inserts wait for the first transaction. A rollback frees the key.
    row, created = IdempotencyKey.objects.get_or_create(
        tenant_id=principal.tenant_id,
        idempotency_key=hashlib.sha256(key.encode()).hexdigest(),
        defaults={"request_hash": fingerprint},
    )
    if not created:
        if row.request_hash != fingerprint:
            raise FeatureError("IDEMPOTENCY_CONFLICT", 409)
        return row.response
    row.response = execute(handler, principal, "POST", payload)
    row.save(update_fields=["response"])
    return row.response


def parse_body(request):
    if request.content_type != "application/json":
        raise FeatureError("JSON_REQUIRED", 415)
    try:
        if len(request.body) > MAX_BYTES:
            raise FeatureError("PAYLOAD_TOO_LARGE", 413)
        data = json.loads(request.body.decode("utf-8"))
        if not isinstance(data, dict):
            raise FeatureError("OBJECT_REQUIRED")
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except RequestDataTooBig as exc:
        raise FeatureError("PAYLOAD_TOO_LARGE", 413) from exc
    except (ValueError, RecursionError) as exc:
        raise FeatureError("INVALID_JSON") from exc
    return data


def endpoint(plugin, handler, *, rate_limiter=limiter):
    feature = plugin.manifest.feature_id

    @require_http_methods(["GET", "POST"])
    def dispatch(request, slug=None):
        try:
            principal = enforce_auth_guard(
                request,
                required_roles=plugin.roles,
                resource_workspace_slug=slug or request.GET.get("workspace"),
            )
            allowed, _ = rate_limiter.allow(principal.tenant_id, feature)
            if not allowed:
                raise FeatureError("RATE_LIMITED", 429)
            if request.method == "GET":
                result = execute(
                    handler,
                    principal,
                    "GET",
                    {k: v for k, v in request.GET.items() if k != "workspace"},
                )
            else:
                result = mutate(
                    feature,
                    handler,
                    principal,
                    request.headers.get("Idempotency-Key", ""),
                    parse_body(request),
                )
            return no_store_json_response(result)
        except AuthError as exc:
            return exc.to_response()
        except FeatureError as exc:
            return no_store_json_response({"code": exc.code}, exc.status)
        except (RedisError, DatabaseError) as exc:
            logger.error(
                "R40 dependency unavailable for %s (%s)", feature, type(exc).__name__
            )
            return no_store_json_response({"code": "DEPENDENCY_UNAVAILABLE"}, 503)

    return dispatch
