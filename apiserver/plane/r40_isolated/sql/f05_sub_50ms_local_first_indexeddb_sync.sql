-- Isolated PostgreSQL DDL for R40-F05 (sub-50ms-local-first-indexeddb-sync)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_core_f05_state_f05 (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    audit_checksum VARCHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    usage_units INTEGER NOT NULL DEFAULT 1,
    deleted_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f05_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f05_t_status ON open_source_jira_plane_core_f05_state_f05 (tenant_id, status);

CREATE INDEX IF NOT EXISTS idx_r40_f05_t_created ON open_source_jira_plane_core_f05_state_f05 (tenant_id, created_at);
