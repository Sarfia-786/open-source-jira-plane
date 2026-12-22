-- Isolated PostgreSQL DDL for R40-F57 (incident-to-hotfix-fast-track-sla-timer)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_incident_fasttracks_f57 (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
    payload_json JSONB,
    result_json JSONB,
    version INTEGER NOT NULL DEFAULT 1,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f57_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f57_tenant_created
    ON open_source_jira_plane_incident_fasttracks_f57 (
        tenant_id,
        created_at DESC
    );
