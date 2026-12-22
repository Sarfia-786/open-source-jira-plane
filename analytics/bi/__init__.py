"""Embedded analytics and executive dashboards package (R40-F23)."""

from analytics.bi.r37_embedded_analytics_executive_dashboards_adapter import (
    compute_kpi_rollup,
    compute_payload_hash,
    get_rsa_keypair,
    mint_and_verify_embed_jwt,
)
from analytics.bi.r37_embedded_analytics_executive_dashboards_schema import (
    DEFAULT_SCHEDULE_CRON,
    DEFAULT_TTL_SECONDS,
    ENTITY_TABLE,
    EVENT_TYPE,
    FEATURE_ID,
    MAX_TTL_SECONDS,
    MIN_TTL_SECONDS,
    SCHEMA_VERSION,
    BiEmbedRequest,
    WidgetMetric,
    validate_bi_embed_payload,
    validate_identifier,
)
from analytics.bi.r37_embedded_analytics_executive_dashboards_service import (
    execute_bi_embed,
)

__all__ = [
    "BiEmbedRequest",
    "DEFAULT_SCHEDULE_CRON",
    "DEFAULT_TTL_SECONDS",
    "ENTITY_TABLE",
    "EVENT_TYPE",
    "FEATURE_ID",
    "MAX_TTL_SECONDS",
    "MIN_TTL_SECONDS",
    "SCHEMA_VERSION",
    "WidgetMetric",
    "compute_kpi_rollup",
    "compute_payload_hash",
    "execute_bi_embed",
    "get_rsa_keypair",
    "mint_and_verify_embed_jwt",
    "validate_bi_embed_payload",
    "validate_identifier",
]
