"""Domain service for R40-F38 standalone L1 SaaS web application."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

from apps.standalone_web.standalone_web_application_schema import (
    DEFAULT_ROUTES,
    EVENT_TYPE,
    FEATURE_ID,
    MAX_ONBOARDING_TARGET_SECONDS,
    SCHEMA_VERSION,
    VALID_WCAG_LEVELS,
    StandaloneWebApplicationRequest,
)


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to canonical UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    workspace_slug: str,
    digest_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Construct a CloudEvents 1.0 envelope for the web shell manifest."""
    event_seed = (
        f"{FEATURE_ID}:{tenant_id}:{idempotency_key}:"
        f"{workspace_slug}:{digest_sha256}"
    )
    event_id = hashlib.sha256(event_seed.encode("utf-8")).hexdigest()[:32]
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"//kestrel/tenants/{tenant_id}/apps/standalone_web",
        "type": EVENT_TYPE,
        "subject": f"{FEATURE_ID}:{workspace_slug}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "data": data,
    }


class StandaloneWebApplicationService:
    """Builds standalone L1 SaaS web shell manifests with SLA checks."""

    def build_manifest(
        self,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        request: StandaloneWebApplicationRequest,
    ) -> dict[str, Any]:
        """Build, validate, hash, and wrap an L1 web shell manifest."""
        started = time.perf_counter()

        if request.schema_version != SCHEMA_VERSION:
            raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

        routes_list = list(request.routes)
        default_routes_set = set(DEFAULT_ROUTES)
        missing_defaults = sorted(default_routes_set - set(routes_list))
        wcag_compliant = request.wcag_level in VALID_WCAG_LEVELS
        zero_kestrel_dep = request.kestrel_dependency_free is True
        onboarding_sla_met = (
            request.onboarding_target_seconds <= MAX_ONBOARDING_TARGET_SECONDS
        )
        p3_kestrel_dependencies: list[str] = []

        manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "tier": "L1",
            "workspace_slug": request.workspace_slug,
            "webshell_contract": request.webshell_contract,
            "routes": routes_list,
            "missing_default_routes": missing_defaults,
            "sso_providers": list(request.sso_providers),
            "wcag": {
                "standard": "WCAG 2.2",
                "level": request.wcag_level,
                "compliant": wcag_compliant,
            },
            "onboarding_target_seconds": request.onboarding_target_seconds,
            "kestrel_dependency_free": zero_kestrel_dep,
            "p3_kestrel_dependencies": p3_kestrel_dependencies,
        }

        manifest_bytes = _canonical_json_bytes(manifest)
        digest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()

        sla_met = wcag_compliant and zero_kestrel_dep and onboarding_sla_met
        measured_latency_ms = round((time.perf_counter() - started) * 1000, 3)

        event_data = {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "workspace_slug": request.workspace_slug,
            "webshell_contract": request.webshell_contract,
            "route_count": len(routes_list),
            "sso_providers": list(request.sso_providers),
            "wcag_level": request.wcag_level,
            "wcag_compliant": wcag_compliant,
            "onboarding_target_seconds": request.onboarding_target_seconds,
            "kestrel_dependency_free": zero_kestrel_dep,
            "p3_kestrel_dependencies": p3_kestrel_dependencies,
            "digest_sha256": digest_sha256,
            "sla_met": sla_met,
            "measured_latency_ms": measured_latency_ms,
        }
        cloudevent = _build_cloudevent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            workspace_slug=request.workspace_slug,
            digest_sha256=digest_sha256,
            data=event_data,
        )

        return {
            "schema_version": SCHEMA_VERSION,
            "feature_id": FEATURE_ID,
            "event_type": EVENT_TYPE,
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            "workspace_slug": request.workspace_slug,
            "webshell_contract": request.webshell_contract,
            "routes": routes_list,
            "missing_default_routes": missing_defaults,
            "sso_providers": list(request.sso_providers),
            "wcag_level": request.wcag_level,
            "wcag_compliant": wcag_compliant,
            "onboarding_target_seconds": request.onboarding_target_seconds,
            "kestrel_dependency_free": zero_kestrel_dep,
            "p3_kestrel_dependencies": p3_kestrel_dependencies,
            "manifest": manifest,
            "digest_sha256": digest_sha256,
            "manifest_sha256": digest_sha256,
            "sla_met": sla_met,
            "measured_latency_ms": measured_latency_ms,
            "cloudevent": cloudevent,
        }
