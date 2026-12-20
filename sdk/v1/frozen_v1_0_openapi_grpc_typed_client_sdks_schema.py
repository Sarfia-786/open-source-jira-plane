"""Schema validation for R40-F16 frozen v1.0 OpenAPI/gRPC client SDKs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F16"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.frozen_v1_0_openapi_grpc_typed_client_sdks.v1"
ENTITY_TABLE = "open_source_jira_plane_api_key_grants_f16"

SUPPORTED_SDKS: frozenset[str] = frozenset({"typescript", "python", "go"})
DEFAULT_TARGET_SDKS: tuple[str, ...] = ("typescript", "python")
DEFAULT_GRANT_SCOPES: tuple[str, ...] = ("issues:read", "cycles:read")
DEFAULT_KEY_LABEL = "sdk-v1-grant"
DEFAULT_CONTRACT_VERSION = "1.0.0"

_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
_VALID_METHODS: frozenset[str] = frozenset(
    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "GRPC"}
)


@dataclass(frozen=True)
class EndpointSpec:
    """Validated OpenAPI 3.1 or gRPC endpoint contract definition."""

    path: str
    method: str
    request_schema: str
    response_schema: str
    deprecated: bool = False

    def to_canonical_dict(self) -> dict[str, Any]:
        """Return a canonical dictionary representation for hashing."""
        return {
            "deprecated": self.deprecated,
            "method": self.method,
            "path": self.path,
            "request_schema": self.request_schema,
            "response_schema": self.response_schema,
        }


@dataclass(frozen=True)
class FrozenSdkRequest:
    """Validated request payload for R40-F16 contract freezing."""

    contract_version: str
    endpoints: tuple[EndpointSpec, ...]
    previous_endpoints: tuple[EndpointSpec, ...]
    target_sdks: tuple[str, ...]
    grant_scopes: tuple[str, ...]
    key_label: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _parse_endpoint(raw: Any, idx: int, field_name: str) -> EndpointSpec:
    if not isinstance(raw, dict):
        raise ValueError(f"{field_name}[{idx}] must be a dict")
    path = _require_non_empty_str(raw.get("path"), f"{field_name}[{idx}].path")
    method_raw = _require_non_empty_str(
        raw.get("method"), f"{field_name}[{idx}].method"
    )
    method = method_raw.upper()
    if method not in _VALID_METHODS:
        raise ValueError(
            f"{field_name}[{idx}].method must be one of "
            f"{sorted(_VALID_METHODS)}"
        )
    req_schema = _require_non_empty_str(
        raw.get("request_schema"), f"{field_name}[{idx}].request_schema"
    )
    resp_schema = _require_non_empty_str(
        raw.get("response_schema"), f"{field_name}[{idx}].response_schema"
    )
    deprecated = raw.get("deprecated", False)
    if not isinstance(deprecated, bool):
        raise ValueError(f"{field_name}[{idx}].deprecated must be a bool")
    return EndpointSpec(
        path=path,
        method=method,
        request_schema=req_schema,
        response_schema=resp_schema,
        deprecated=deprecated,
    )


def _parse_endpoints_list(
    raw_list: Any,
    field_name: str,
    *,
    allow_empty: bool,
) -> tuple[EndpointSpec, ...]:
    if not isinstance(raw_list, list):
        raise ValueError(f"{field_name} must be a list of endpoint dicts")
    if not allow_empty and len(raw_list) == 0:
        raise ValueError(f"{field_name} must be a non-empty list")
    return tuple(
        _parse_endpoint(item, idx, field_name)
        for idx, item in enumerate(raw_list)
    )


def validate_frozen_sdk_payload(payload: dict[str, Any]) -> FrozenSdkRequest:
    """Strictly validate an R40-F16 request payload.

    Raises ValueError on any missing or malformed field.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    version_raw = payload.get("contract_version", DEFAULT_CONTRACT_VERSION)
    contract_version = _require_non_empty_str(version_raw, "contract_version")
    if not _SEMVER_RE.match(contract_version):
        raise ValueError(
            "contract_version must match semver ^\\d+\\.\\d+\\.\\d+$"
        )

    if "endpoints" not in payload:
        raise ValueError("endpoints is required")
    endpoints = _parse_endpoints_list(
        payload["endpoints"], "endpoints", allow_empty=False
    )

    prev_raw = payload.get("previous_endpoints")
    if prev_raw is None:
        previous_endpoints: tuple[EndpointSpec, ...] = ()
    else:
        previous_endpoints = _parse_endpoints_list(
            prev_raw, "previous_endpoints", allow_empty=True
        )

    sdks_raw = payload.get("target_sdks")
    if sdks_raw is None:
        target_sdks = DEFAULT_TARGET_SDKS
    else:
        if not isinstance(sdks_raw, list) or len(sdks_raw) == 0:
            raise ValueError("target_sdks must be a non-empty list of strings")
        parsed_sdks: list[str] = []
        for idx, sdk_name in enumerate(sdks_raw):
            name = _require_non_empty_str(
                sdk_name, f"target_sdks[{idx}]"
            ).lower()
            if name not in SUPPORTED_SDKS:
                raise ValueError(
                    f"target_sdks[{idx}] must be one of "
                    f"{sorted(SUPPORTED_SDKS)}"
                )
            if name not in parsed_sdks:
                parsed_sdks.append(name)
        target_sdks = tuple(parsed_sdks)

    scopes_raw = payload.get("grant_scopes")
    if scopes_raw is None:
        grant_scopes = DEFAULT_GRANT_SCOPES
    else:
        if not isinstance(scopes_raw, list):
            raise ValueError("grant_scopes must be a list of strings")
        parsed_scopes: list[str] = []
        for idx, scope in enumerate(scopes_raw):
            clean = _require_non_empty_str(scope, f"grant_scopes[{idx}]")
            if clean not in parsed_scopes:
                parsed_scopes.append(clean)
        grant_scopes = tuple(parsed_scopes)

    label_raw = payload.get("key_label", DEFAULT_KEY_LABEL)
    key_label = _require_non_empty_str(label_raw, "key_label")

    return FrozenSdkRequest(
        contract_version=contract_version,
        endpoints=endpoints,
        previous_endpoints=previous_endpoints,
        target_sdks=target_sdks,
        grant_scopes=grant_scopes,
        key_label=key_label,
    )
