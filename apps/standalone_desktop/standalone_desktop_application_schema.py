"""Schema validation for R40-F39 standalone desktop applications."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F39"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.standalone_desktop_application.v1"
SHELL_CONTRACT = "contracts.desktop.shell.v1"

VALID_PLATFORMS: frozenset[str] = frozenset({"macos", "windows", "linux"})
VALID_KEYCHAIN_BACKENDS: frozenset[str] = frozenset(
    {"keychain", "credential-manager", "libsecret"}
)
PLATFORM_KEYCHAIN_MAP: dict[str, str] = {
    "macos": "keychain",
    "windows": "credential-manager",
    "linux": "libsecret",
}
SHA256_HEX_PATTERN = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class PendingDelta:
    """Single SQLite revision record pending reconciliation."""

    entity_id: str
    client_rev: int
    server_rev: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize the delta record into a plain dictionary."""
        return {
            "entity_id": self.entity_id,
            "client_rev": self.client_rev,
            "server_rev": self.server_rev,
        }


@dataclass(frozen=True)
class StandaloneDesktopApplicationRequest:
    """Validated payload for R40-F39 desktop sync and updater verification."""

    schema_version: str
    platform: str
    shell_contract: str
    sqlite_encrypted: bool
    keychain_backend: str
    air_gapped_mode: bool
    pending_deltas: tuple[PendingDelta, ...]
    updater_artifact_sha256: str
    expected_updater_sha256: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the validated request into a plain dictionary."""
        return {
            "schema_version": self.schema_version,
            "platform": self.platform,
            "shell_contract": self.shell_contract,
            "sqlite_encrypted": self.sqlite_encrypted,
            "keychain_backend": self.keychain_backend,
            "air_gapped_mode": self.air_gapped_mode,
            "pending_deltas": [d.to_dict() for d in self.pending_deltas],
            "updater_artifact_sha256": self.updater_artifact_sha256,
            "expected_updater_sha256": self.expected_updater_sha256,
        }


def _validate_sha256_hex(value: Any, field_name: str) -> str:
    """Validate that a field is a 64-character lowercase hex SHA-256."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty SHA-256 hex")
    normalized = value.strip().lower()
    if not SHA256_HEX_PATTERN.match(normalized):
        raise ValueError(f"{field_name} must be a 64-char hex SHA-256 digest")
    return normalized


def _validate_non_negative_int(value: Any, field_name: str) -> int:
    """Ensure revision value is a non-negative integer (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")
    return value


def _validate_pending_deltas(raw_deltas: Any) -> tuple[PendingDelta, ...]:
    """Validate pending SQLite delta records."""
    if raw_deltas is None:
        return ()
    if not isinstance(raw_deltas, (list, tuple)):
        raise ValueError("pending_deltas must be a list of dictionaries")
    validated: list[PendingDelta] = []
    for index, entry in enumerate(raw_deltas):
        if not isinstance(entry, dict):
            raise ValueError(f"pending_deltas[{index}] must be a dictionary")
        raw_entity = entry.get("entity_id")
        if not isinstance(raw_entity, str) or not raw_entity.strip():
            raise ValueError(
                f"pending_deltas[{index}].entity_id must be non-empty"
            )
        client_rev = _validate_non_negative_int(
            entry.get("client_rev"),
            f"pending_deltas[{index}].client_rev",
        )
        server_rev = _validate_non_negative_int(
            entry.get("server_rev"),
            f"pending_deltas[{index}].server_rev",
        )
        validated.append(
            PendingDelta(
                entity_id=raw_entity.strip(),
                client_rev=client_rev,
                server_rev=server_rev,
            )
        )
    return tuple(validated)


def validate_standalone_desktop_payload(
    payload: dict[str, Any],
) -> StandaloneDesktopApplicationRequest:
    """Validate an incoming R40-F39 payload dict or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    raw_schema = payload.get("schema_version", SCHEMA_VERSION)
    if raw_schema != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    raw_platform = payload.get("platform")
    if not isinstance(raw_platform, str) or not raw_platform.strip():
        raise ValueError("platform must be one of macos, windows, or linux")
    platform = raw_platform.strip().lower()
    if platform not in VALID_PLATFORMS:
        raise ValueError("platform must be one of macos, windows, or linux")

    raw_contract = payload.get("shell_contract", SHELL_CONTRACT)
    if not isinstance(raw_contract, str) or raw_contract != SHELL_CONTRACT:
        raise ValueError(f"shell_contract must be '{SHELL_CONTRACT}'")

    raw_sqlite = payload.get("sqlite_encrypted", True)
    if not isinstance(raw_sqlite, bool):
        raise ValueError("sqlite_encrypted must be a boolean")

    raw_keychain = payload.get("keychain_backend")
    if raw_keychain is None:
        keychain_backend = PLATFORM_KEYCHAIN_MAP[platform]
    else:
        if not isinstance(raw_keychain, str) or not raw_keychain.strip():
            raise ValueError(
                "keychain_backend must be keychain, credential-manager, "
                "or libsecret"
            )
        keychain_backend = raw_keychain.strip().lower()
        if keychain_backend not in VALID_KEYCHAIN_BACKENDS:
            raise ValueError(
                "keychain_backend must be keychain, credential-manager, "
                "or libsecret"
            )

    raw_air_gapped = payload.get("air_gapped_mode", False)
    if not isinstance(raw_air_gapped, bool):
        raise ValueError("air_gapped_mode must be a boolean")

    pending_deltas = _validate_pending_deltas(payload.get("pending_deltas"))

    updater_sha256 = _validate_sha256_hex(
        payload.get("updater_artifact_sha256"),
        "updater_artifact_sha256",
    )

    raw_expected = payload.get("expected_updater_sha256")
    expected_sha256: str | None = None
    if raw_expected is not None:
        expected_sha256 = _validate_sha256_hex(
            raw_expected,
            "expected_updater_sha256",
        )

    return StandaloneDesktopApplicationRequest(
        schema_version=raw_schema,
        platform=platform,
        shell_contract=raw_contract,
        sqlite_encrypted=raw_sqlite,
        keychain_backend=keychain_backend,
        air_gapped_mode=raw_air_gapped,
        pending_deltas=pending_deltas,
        updater_artifact_sha256=updater_sha256,
        expected_updater_sha256=expected_sha256,
    )
