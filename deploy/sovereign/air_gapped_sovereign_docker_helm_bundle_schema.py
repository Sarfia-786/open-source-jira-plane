"""Schema and validation for R40-F31 air-gapped sovereign bundle."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F31"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.air_gapped_sovereign_docker_helm_bundle.v1"
SLA_BOOT_SECONDS = 90.0


@dataclass(frozen=True)
class HelmChartSpec:
    """Validated specification for a single Helm chart in a bundle."""

    name: str
    version: str
    sha256: str | None = None


@dataclass(frozen=True)
class AirGappedBundleRequest:
    """Validated request payload for R40-F31 bundle reconciliation."""

    release_tag: str
    registry_mirror: str
    helm_charts: tuple[HelmChartSpec, ...]
    air_gapped: bool = True
    sovereign_region: str = "in-south-1"
    measured_boot_seconds: float = 42.0


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_chart(item: Any, index: int) -> HelmChartSpec:
    if not isinstance(item, dict):
        raise ValueError(f"helm_charts[{index}] must be a dict")
    name = _require_non_empty_str(
        item.get("name"), f"helm_charts[{index}].name"
    )
    version = _require_non_empty_str(
        item.get("version"), f"helm_charts[{index}].version"
    )
    raw_sha = item.get("sha256")
    sha256: str | None = None
    if raw_sha is not None:
        sha256 = _require_non_empty_str(
            raw_sha, f"helm_charts[{index}].sha256"
        )
    return HelmChartSpec(name=name, version=version, sha256=sha256)


def validate_bundle_payload(payload: dict[str, Any]) -> AirGappedBundleRequest:
    """Validate and normalize an R40-F31 input payload dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    release_tag = _require_non_empty_str(
        payload.get("release_tag"), "release_tag"
    )
    registry_mirror = _require_non_empty_str(
        payload.get("registry_mirror"), "registry_mirror"
    )

    raw_charts = payload.get("helm_charts")
    if not isinstance(raw_charts, list) or not raw_charts:
        raise ValueError("helm_charts must be a non-empty list")
    charts = tuple(
        _validate_chart(item, idx) for idx, item in enumerate(raw_charts)
    )

    air_gapped = payload.get("air_gapped", True)
    if not isinstance(air_gapped, bool):
        raise ValueError("air_gapped must be a bool")

    sovereign_region = _require_non_empty_str(
        payload.get("sovereign_region", "in-south-1"), "sovereign_region"
    )

    raw_boot = payload.get("measured_boot_seconds", 42.0)
    if isinstance(raw_boot, bool) or not isinstance(raw_boot, (int, float)):
        raise ValueError("measured_boot_seconds must be a number >= 0")
    measured_boot = float(raw_boot)
    if measured_boot < 0:
        raise ValueError("measured_boot_seconds must be >= 0")

    return AirGappedBundleRequest(
        release_tag=release_tag,
        registry_mirror=registry_mirror,
        helm_charts=charts,
        air_gapped=air_gapped,
        sovereign_region=sovereign_region,
        measured_boot_seconds=measured_boot,
    )
