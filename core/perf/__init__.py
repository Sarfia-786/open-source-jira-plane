"""R40-F21 edge caching and streaming latency optimization exports."""

from core.perf.edge_caching_streaming_latency_optimization_schema import (
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
)
from core.perf.edge_caching_streaming_latency_optimization_service import (
    execute_edge_perf,
)

__all__ = [
    "ENTITY_TABLE",
    "EVENT_TYPE",
    "FEATURE_ID",
    "SCHEMA_VERSION",
    "execute_edge_perf",
]
