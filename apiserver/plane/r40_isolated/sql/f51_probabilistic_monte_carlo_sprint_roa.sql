-- Isolated PostgreSQL DDL for R40-F51 (probabilistic-monte-carlo-sprint-roadmap-forecaster)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_montecarlo_forecasts_f51 (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
    payload_json JSONB,
    result_json JSONB,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_r40_f51_tenant_idem
    ON open_source_jira_plane_montecarlo_forecasts_f51 (
        tenant_id,
        idempotency_key
    );

CREATE INDEX IF NOT EXISTS idx_r40_f51_tenant_created
    ON open_source_jira_plane_montecarlo_forecasts_f51 (
        tenant_id,
        created_at DESC
    );
