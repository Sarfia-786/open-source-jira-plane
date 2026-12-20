"""Import-friendly alias package for infra/multi-region (R40-F36)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_TARGET_MODULE_NAME = "_kestrel_r40_f36_multi_region_adapter_alias"
_ADAPTER_PATH = (
    Path(__file__).resolve().parent.parent
    / "multi-region"
    / "active_active_multi_region_geo_replication_adapter.py"
)


def _load_adapter() -> ModuleType:
    if _TARGET_MODULE_NAME in sys.modules:
        return sys.modules[_TARGET_MODULE_NAME]
    spec = importlib.util.spec_from_file_location(
        _TARGET_MODULE_NAME,
        _ADAPTER_PATH,
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load adapter at {_ADAPTER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[_TARGET_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


_adapter = _load_adapter()

EVENT_TYPE = _adapter.EVENT_TYPE
FEATURE_ID = _adapter.FEATURE_ID
GeoReplicationAdapter = _adapter.GeoReplicationAdapter
SCHEMA_VERSION = _adapter.SCHEMA_VERSION
SLA_GLOBAL_P95_TTFB_MS = _adapter.SLA_GLOBAL_P95_TTFB_MS
execute_r40_f36 = _adapter.execute_r40_f36
validate_geo_replication_payload = _adapter.validate_geo_replication_payload

__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "GeoReplicationAdapter",
    "SCHEMA_VERSION",
    "SLA_GLOBAL_P95_TTFB_MS",
    "execute_r40_f36",
    "validate_geo_replication_payload",
]
