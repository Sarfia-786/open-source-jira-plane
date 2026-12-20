"""LightRAG multi-hop graph enrichment package (R40-F28)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_PKG_DIR = Path(__file__).resolve().parent


def _load_local(mod_name: str, filename: str) -> ModuleType:
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    path = _PKG_DIR / filename
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module {filename} from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


_schema = _load_local(
    "kestrel_r40_f28_schema",
    "r42_lightrag_multi_hop_context_enrichment_schema.py",
)
_adapter = _load_local(
    "kestrel_r40_f28_adapter",
    "r42_lightrag_multi_hop_context_enrichment_adapter.py",
)

FEATURE_ID = _schema.FEATURE_ID
SCHEMA_VERSION = _schema.SCHEMA_VERSION
EVENT_TYPE = _schema.EVENT_TYPE
SLA_QUERY_MS = _schema.SLA_QUERY_MS
validate_graph_rag_payload = _schema.validate_graph_rag_payload
R42LightRagGraphAdapter = _adapter.R42LightRagGraphAdapter
execute_r40_f28 = _adapter.execute_r40_f28

__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "R42LightRagGraphAdapter",
    "SCHEMA_VERSION",
    "SLA_QUERY_MS",
    "execute_r40_f28",
    "validate_graph_rag_payload",
]
