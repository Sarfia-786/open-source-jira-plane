"""Domain service for R40-F31 air-gapped sovereign Docker/Helm bundle."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from .air_gapped_sovereign_docker_helm_bundle_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_BOOT_SECONDS,
    AirGappedBundleRequest,
    HelmChartSpec,
    validate_bundle_payload,
)

_DEFAULT_SIGNING_ENV = "KESTREL_R40_F31_SIGNING_KEY"
_FALLBACK_SIGNING_KEY = "kestrel-sovereign-bundle-dev-key"


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def _resolve_signing_key(signing_key: bytes | None) -> bytes:
    if signing_key is not None:
        return signing_key
    raw = os.environ.get(_DEFAULT_SIGNING_ENV, _FALLBACK_SIGNING_KEY)
    return raw.encode("utf-8")


def compute_chart_digest(chart: HelmChartSpec) -> str:
    """Compute a deterministic SHA-256 digest for a Helm chart spec."""
    material = _canonical_json(
        {
            "declared_sha256": chart.sha256 or "",
            "name": chart.name,
            "version": chart.version,
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def compute_bundle_sha256(manifest: dict[str, Any]) -> str:
    """Compute the aggregate SHA-256 digest for the bundle manifest."""
    return hashlib.sha256(
        _canonical_json(manifest).encode("utf-8")
    ).hexdigest()


def sign_release_manifest(bundle_sha256: str, signing_key: bytes) -> str:
    """Sign a bundle manifest digest using HMAC-SHA256."""
    return hmac.new(
        signing_key, bundle_sha256.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_release_signature(
    bundle_sha256: str, signature: str, signing_key: bytes
) -> bool:
    """Verify an HMAC-SHA256 release signature in constant time."""
    expected = sign_release_manifest(bundle_sha256, signing_key)
    return hmac.compare_digest(expected, signature)


def build_reconciliation_plan(
    request: AirGappedBundleRequest,
    chart_digests: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """Build declarative GitOps reconciliation steps for the bundle."""
    steps: list[dict[str, Any]] = [
        {
            "action": "verify_registry_mirror",
            "order": 1,
            "target": request.registry_mirror,
        },
        {
            "action": "enforce_air_gap_policy",
            "air_gapped": request.air_gapped,
            "order": 2,
            "region": request.sovereign_region,
        },
    ]
    next_order = 3
    for chart, digest_entry in zip(
        request.helm_charts, chart_digests, strict=True
    ):
        steps.append(
            {
                "action": "reconcile_helm_chart",
                "chart": chart.name,
                "order": next_order,
                "sha256": digest_entry["sha256"],
                "version": chart.version,
            }
        )
        next_order += 1
    return steps


def build_cloudevent(
    tenant_id: str, actor_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Wrap an R40-F31 result payload in a CloudEvents 1.0 envelope."""
    return {
        "datacontenttype": "application/json",
        "data": data,
        "id": str(uuid.uuid4()),
        "source": f"/kestrel/tenants/{tenant_id}/deploy/sovereign",
        "specversion": "1.0",
        "subject": f"{FEATURE_ID}:{actor_id}",
        "time": datetime.now(timezone.utc).isoformat(),
        "type": EVENT_TYPE,
    }


class AirGappedSovereignBundleService:
    """Service that verifies, digests, and signs sovereign Helm bundles."""

    def __init__(self, signing_key: bytes | None = None) -> None:
        self._signing_key = _resolve_signing_key(signing_key)

    def process(
        self, tenant_id: str, actor_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Validate payload, build manifest, sign, and return result dict."""
        request = validate_bundle_payload(payload)
        chart_digests = [
            {
                "name": chart.name,
                "sha256": compute_chart_digest(chart),
                "version": chart.version,
            }
            for chart in request.helm_charts
        ]
        manifest = {
            "air_gapped": request.air_gapped,
            "charts": chart_digests,
            "registry_mirror": request.registry_mirror,
            "release_tag": request.release_tag,
            "sovereign_region": request.sovereign_region,
        }
        bundle_sha256 = compute_bundle_sha256(manifest)
        release_signature = sign_release_manifest(
            bundle_sha256, self._signing_key
        )
        signature_verified = verify_release_signature(
            bundle_sha256, release_signature, self._signing_key
        )
        reconciliation_steps = build_reconciliation_plan(
            request, chart_digests
        )
        sla_met = request.measured_boot_seconds < SLA_BOOT_SECONDS

        event_data = {
            "bundle_sha256": bundle_sha256,
            "chart_count": len(chart_digests),
            "feature_id": FEATURE_ID,
            "measured_boot_seconds": request.measured_boot_seconds,
            "release_tag": request.release_tag,
            "sla_met": sla_met,
            "sovereign_region": request.sovereign_region,
        }
        cloudevent = build_cloudevent(tenant_id, actor_id, event_data)

        return {
            "air_gapped": request.air_gapped,
            "bundle_sha256": bundle_sha256,
            "chart_count": len(chart_digests),
            "chart_digests": chart_digests,
            "cloudevent": cloudevent,
            "event_type": EVENT_TYPE,
            "feature_id": FEATURE_ID,
            "measured_boot_seconds": request.measured_boot_seconds,
            "reconciliation_steps": reconciliation_steps,
            "registry_mirror": request.registry_mirror,
            "release_signature": release_signature,
            "release_tag": request.release_tag,
            "schema_version": SCHEMA_VERSION,
            "signature_verified": signature_verified,
            "sla_met": sla_met,
            "sovereign_region": request.sovereign_region,
        }
