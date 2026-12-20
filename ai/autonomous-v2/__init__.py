"""R40-F35 self-optimizing autonomous domain agent v2 package."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_ADAPTER_MODULE_NAME = (
    "_kestrel_r40_f35_self_optimizing_autonomous_domain_agent_v2_adapter"
)


def _load_sibling(module_name: str, filename: str) -> ModuleType:
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load sibling module: {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_adapter = _load_sibling(
    _ADAPTER_MODULE_NAME,
    "self_optimizing_autonomous_domain_agent_v2_adapter.py",
)

AutonomousAgentV2Adapter = _adapter.AutonomousAgentV2Adapter
EVENT_TYPE = _adapter.EVENT_TYPE
FEATURE_ID = _adapter.FEATURE_ID
SCHEMA_VERSION = _adapter.SCHEMA_VERSION
SLA_SPINUP_MS = _adapter.SLA_SPINUP_MS
execute_r40_f35 = _adapter.execute_r40_f35
validate_agent_v2_payload = _adapter.validate_agent_v2_payload

__all__ = [
    "AutonomousAgentV2Adapter",
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "SLA_SPINUP_MS",
    "execute_r40_f35",
    "validate_agent_v2_payload",
]
