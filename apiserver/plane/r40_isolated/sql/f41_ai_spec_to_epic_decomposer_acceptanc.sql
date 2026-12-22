-- Isolated PostgreSQL DDL for R40-F41 (ai-spec-to-epic-decomposer-acceptance-criteria)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_spec_decompositions_f41 (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    payload_json JSONB,
    result_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f41_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f41_tenant_created
    ON open_source_jira_plane_spec_decompositions_f41 (tenant_id, created_at);
