-- Isolated PostgreSQL DDL for R40-F22 (r11-crdt-multiplayer-co-editing-presence)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_collab_crdt_snapshots_f22 (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    version INTEGER NOT NULL DEFAULT 1,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    audit_checksum VARCHAR(64) NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f22_tenant_updated
    ON open_source_jira_plane_collab_crdt_snapshots_f22 (tenant_id, is_deleted, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_r40_f22_tenant_status
    ON open_source_jira_plane_collab_crdt_snapshots_f22 (tenant_id, status);
