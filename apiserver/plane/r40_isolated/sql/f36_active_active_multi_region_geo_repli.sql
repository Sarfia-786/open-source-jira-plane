-- Isolated PostgreSQL DDL for R40-F36 (active-active-multi-region-geo-replication)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_regional_shard_directory_f36 (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
    event_type TEXT NOT NULL,
    region_code TEXT NOT NULL,
    shard_key TEXT NOT NULL,
    endpoint_url TEXT NOT NULL,
    routing_sha256 CHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f36_tenant_idem
        UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f36_tenant_created
    ON open_source_jira_plane_regional_shard_directory_f36 (
        tenant_id,
        created_at DESC
    );
