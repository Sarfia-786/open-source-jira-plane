"""Cryptographic adapter utilities for R40-F16 frozen v1.0 client SDKs."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from typing import Any

from sdk.v1.frozen_v1_0_openapi_grpc_typed_client_sdks_schema import (
    EndpointSpec,
)

_DEFAULT_SIGNING_SECRET = "plane-r40-f16-dev-signing-key"


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def canonical_contract_digest(
    *,
    contract_version: str,
    endpoints: tuple[EndpointSpec, ...],
) -> str:
    """Compute SHA-256 digest over canonical sorted endpoint definitions."""
    sorted_defs = sorted(
        (ep.to_canonical_dict() for ep in endpoints),
        key=lambda item: (item["path"], item["method"]),
    )
    envelope = {
        "contract_version": contract_version,
        "endpoints": sorted_defs,
        "protocol": "openapi-3.1+grpc-v1.0",
    }
    encoded = _canonical_json(envelope).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def detect_breaking_changes(
    *,
    previous_endpoints: tuple[EndpointSpec, ...],
    current_endpoints: tuple[EndpointSpec, ...],
) -> list[dict[str, str]]:
    """Detect removals or incompatible schema changes since previous spec.

    Removing an endpoint or altering request_schema/response_schema without
    setting deprecated=True on the current endpoint flags a breaking change.
    """
    if not previous_endpoints:
        return []

    current_map: dict[tuple[str, str], EndpointSpec] = {
        (ep.path, ep.method): ep for ep in current_endpoints
    }
    changes: list[dict[str, str]] = []

    for prev in sorted(
        previous_endpoints, key=lambda ep: (ep.path, ep.method)
    ):
        key = (prev.path, prev.method)
        curr = current_map.get(key)
        if curr is None:
            changes.append(
                {
                    "type": "endpoint_removed",
                    "path": prev.path,
                    "method": prev.method,
                    "detail": "Endpoint removed from frozen contract",
                }
            )
            continue
        if curr.request_schema != prev.request_schema and not curr.deprecated:
            changes.append(
                {
                    "type": "request_schema_changed",
                    "path": prev.path,
                    "method": prev.method,
                    "detail": (
                        f"{prev.request_schema} -> {curr.request_schema}"
                    ),
                }
            )
        if (
            curr.response_schema != prev.response_schema
            and not curr.deprecated
        ):
            changes.append(
                {
                    "type": "response_schema_changed",
                    "path": prev.path,
                    "method": prev.method,
                    "detail": (
                        f"{prev.response_schema} -> {curr.response_schema}"
                    ),
                }
            )
    return changes


def build_sdk_manifests(
    *,
    contract_version: str,
    contract_sha256: str,
    target_sdks: tuple[str, ...],
    endpoint_count: int,
    degraded_mode: bool = False,
) -> list[dict[str, Any]]:
    """Build deterministic typed SDK artifact metadata per target language."""
    package_templates = {
        "typescript": "@kestrel/plane-sdk-v1",
        "python": "kestrel-plane-sdk-v1",
        "go": "github.com/kestrel/plane-sdk-go/v1",
    }
    manifests: list[dict[str, Any]] = []
    mode_tag = "cached-manifest" if degraded_mode else "live-codegen"
    for lang in target_sdks:
        pkg_name = package_templates[lang]
        seed = (
            f"{lang}|{pkg_name}|{contract_version}|"
            f"{contract_sha256}|{endpoint_count}|{mode_tag}"
        )
        artifact_sha256 = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        manifests.append(
            {
                "language": lang,
                "package_name": pkg_name,
                "version": contract_version,
                "endpoint_count": endpoint_count,
                "artifact_sha256": artifact_sha256,
                "generation_mode": mode_tag,
                "typed_clients": ["openapi_3_1", "grpc_v1"],
            }
        )
    return manifests


def build_api_key_grant(
    *,
    tenant_id: str,
    idempotency_key: str,
    key_label: str,
    grant_scopes: tuple[str, ...],
    contract_sha256: str,
) -> dict[str, Any]:
    """Issue a tenant-scoped API key grant record without raw secrets."""
    signing_secret = os.environ.get(
        "PLANE_SDK_SIGNING_SECRET", _DEFAULT_SIGNING_SECRET
    )
    raw_token = f"kpl_{secrets.token_hex(24)}"
    key_prefix = raw_token[:12]
    key_sha256 = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    grant_seed = f"{tenant_id}|{idempotency_key}|{key_label}|{key_sha256}"
    grant_id = (
        "grant_" + hashlib.sha256(grant_seed.encode("utf-8")).hexdigest()[:24]
    )

    attest_payload = _canonical_json(
        {
            "contract_sha256": contract_sha256,
            "grant_id": grant_id,
            "key_prefix": key_prefix,
            "key_sha256": key_sha256,
            "scopes": list(grant_scopes),
            "tenant_id": tenant_id,
        }
    ).encode("utf-8")
    hmac_attestation = hmac.new(
        signing_secret.encode("utf-8"),
        attest_payload,
        hashlib.sha256,
    ).hexdigest()

    return {
        "grant_id": grant_id,
        "key_label": key_label,
        "key_prefix": key_prefix,
        "key_sha256": key_sha256,
        "hmac_attestation": hmac_attestation,
        "scopes": list(grant_scopes),
        "tenant_id": tenant_id,
    }
