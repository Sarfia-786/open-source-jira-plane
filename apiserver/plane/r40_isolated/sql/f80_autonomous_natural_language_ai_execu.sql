-- Isolated PostgreSQL DDL for R40-F80 (autonomous-natural-language-ai-execution)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_autonomous_nl_executors_f80 (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    schema_version VARCHAR(64) NOT NULL DEFAULT 'internal.core.v1',
    payload_hash CHAR(64) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    degraded_fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ NULL,
    created_by VARCHAR(128) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_r40_f80_tenant_idem ON open_source_jira_plane_autonomous_nl_executors_f80 (tenant_id, idempotency_key);

CREATE INDEX IF NOT EXISTS idx_r40_f80_tenant_created ON open_source_jira_plane_autonomous_nl_executors_f80 (tenant_id, is_deleted, created_at DESC);
