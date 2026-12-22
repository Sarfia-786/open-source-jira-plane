"""Import-friendly alias package for ai/autonomous-v2 (R40-F35)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_TARGET_MODULE_NAME = "_kestrel_r40_f35_autonomous_v2_adapter_alias"
_ADAPTER_PATH = (
    Path(__file__).resolve().parent.parent
    / "autonomous-v2"
    / "self_optimizing_autonomous_domain_agent_v2_adapter.py"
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

AutonomousAgentV2Adapter = _adapter.AutonomousAgentV2Adapter
EVENT_TYPE = _adapter.EVENT_TYPE
FEATURE_ID = _adapter.FEATURE_ID
SCHEMA_VERSION = _adapter.SCHEMA_VERSION
execute_r40_f35 = _adapter.execute_r40_f35
validate_agent_v2_payload = _adapter.validate_agent_v2_payload

__all__ = [
    "AutonomousAgentV2Adapter",
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "execute_r40_f35",
    "validate_agent_v2_payload",
]
