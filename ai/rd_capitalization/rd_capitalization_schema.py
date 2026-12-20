"""Schema validation for R&D capitalization ledger (R40-F64)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "internal.core.v1"
VALID_PHASES: frozenset[str] = frozenset(
    {
        "preliminary_project",
        "application_development",
        "post_implementation_maintenance",
    }
)


@dataclass(frozen=True)
class RdLedgerEntry:
    """Validated engineering effort entry for ASC 350-40 classification."""

    epic_id: str
    phase: str
    hours: float
    hourly_rate_usd: float
    sred_eligible: bool = False


@dataclass(frozen=True)
class RdCapitalizationInput:
    """Validated input request for the R40-F64 capitalization ledger."""

    schema_version: str
    fiscal_quarter: str
    entries: tuple[RdLedgerEntry, ...]
    cfo_signed: bool = False
    em_signed: bool = False


@dataclass(frozen=True)
class RdCapitalizationResult:
    """Structured result returned by the R40-F64 capitalization service."""

    feature_id: str
    tenant_id: str
    actor_id: str
    idempotency_key: str
    fiscal_quarter: str
    capex_total_usd: float
    opex_total_usd: float
    sred_eligible_usd: float
    capex_ratio_pct: float
    signoff_locked: bool
    audit_csv_rows: int
    audit_csv: str
    digest_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the result into a plain dictionary."""
        return {
            "feature_id": self.feature_id,
            "tenant_id": self.tenant_id,
            "actor_id": self.actor_id,
            "idempotency_key": self.idempotency_key,
            "fiscal_quarter": self.fiscal_quarter,
            "capex_total_usd": self.capex_total_usd,
            "opex_total_usd": self.opex_total_usd,
            "sred_eligible_usd": self.sred_eligible_usd,
            "capex_ratio_pct": self.capex_ratio_pct,
            "signoff_locked": self.signoff_locked,
            "audit_csv_rows": self.audit_csv_rows,
            "audit_csv": self.audit_csv,
            "digest_sha256": self.digest_sha256,
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = f"{field_name} must be a non-empty string."
        raise ValueError(msg)
    return value.strip()


def _require_positive_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"{field_name} must be a numeric value."
        raise ValueError(msg)
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0.0:
        msg = f"{field_name} must be a finite number > 0."
        raise ValueError(msg)
    return numeric


def _require_bool(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        msg = f"{field_name} must be a boolean."
        raise ValueError(msg)
    return value


def validate_rd_capitalization_payload(
    payload: Mapping[str, Any],
) -> RdCapitalizationInput:
    """Validate and normalize an R40-F64 request payload."""
    if not isinstance(payload, Mapping):
        msg = "payload must be a mapping."
        raise ValueError(msg)

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        msg = f"schema_version must equal '{SCHEMA_VERSION}'."
        raise ValueError(msg)

    fiscal_quarter = _require_non_empty_str(
        payload.get("fiscal_quarter"),
        "fiscal_quarter",
    )

    raw_entries = payload.get("entries")
    if not isinstance(raw_entries, list) or not raw_entries:
        msg = "entries must be a non-empty list."
        raise ValueError(msg)

    entries: list[RdLedgerEntry] = []
    for index, raw_entry in enumerate(raw_entries):
        if not isinstance(raw_entry, Mapping):
            msg = f"entries[{index}] must be a mapping."
            raise ValueError(msg)
        epic_id = _require_non_empty_str(
            raw_entry.get("epic_id"),
            f"entries[{index}].epic_id",
        )
        phase = _require_non_empty_str(
            raw_entry.get("phase"),
            f"entries[{index}].phase",
        )
        if phase not in VALID_PHASES:
            valid = ", ".join(sorted(VALID_PHASES))
            msg = f"entries[{index}].phase must be one of: {valid}."
            raise ValueError(msg)
        hours = _require_positive_float(
            raw_entry.get("hours"),
            f"entries[{index}].hours",
        )
        hourly_rate_usd = _require_positive_float(
            raw_entry.get("hourly_rate_usd"),
            f"entries[{index}].hourly_rate_usd",
        )
        sred_eligible = _require_bool(
            raw_entry.get("sred_eligible", False),
            f"entries[{index}].sred_eligible",
        )
        entries.append(
            RdLedgerEntry(
                epic_id=epic_id,
                phase=phase,
                hours=hours,
                hourly_rate_usd=hourly_rate_usd,
                sred_eligible=sred_eligible,
            )
        )

    cfo_signed = _require_bool(
        payload.get("cfo_signed", False),
        "cfo_signed",
    )
    em_signed = _require_bool(
        payload.get("em_signed", False),
        "em_signed",
    )

    return RdCapitalizationInput(
        schema_version=schema_version,
        fiscal_quarter=fiscal_quarter,
        entries=tuple(entries),
        cfo_signed=cfo_signed,
        em_signed=em_signed,
    )
