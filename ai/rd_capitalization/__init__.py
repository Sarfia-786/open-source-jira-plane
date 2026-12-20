"""R&D Capitalization ASC 350-40 & SR&ED Ledger package (R40-F64)."""

from __future__ import annotations

from .rd_capitalization_adapter import RdCapitalizationAdapter
from .rd_capitalization_schema import (
    RdCapitalizationInput,
    RdCapitalizationResult,
)
from .rd_capitalization_service import execute_r40_f64

__all__ = [
    "RdCapitalizationAdapter",
    "RdCapitalizationInput",
    "RdCapitalizationResult",
    "execute_r40_f64",
]
