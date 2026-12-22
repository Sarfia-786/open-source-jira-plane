-- Isolated PostgreSQL DDL for R40-F53 (deterministic-release-train-freeze-gatekeeper)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_release_gatekeepers_f53 (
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

CREATE UNIQUE INDEX IF NOT EXISTS uq_r40_f53_tenant_idem
    ON open_source_jira_plane_release_gatekeepers_f53 (
        tenant_id,
        idempotency_key
    );

CREATE INDEX IF NOT EXISTS idx_r40_f53_tenant_created
    ON open_source_jira_plane_release_gatekeepers_f53 (
        tenant_id,
        created_at DESC
    );
