-- Isolated PostgreSQL DDL for R40-F37 (cross-org-federated-sharing-data-marketplace)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_ecosystem_federation_links_f37 (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
    event_type TEXT NOT NULL,
    partner_id TEXT NOT NULL,
    federation_protocol TEXT NOT NULL,
    trust_sha256 CHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    audit_checksum CHAR(64) NOT NULL,
    prev_checksum CHAR(64) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f37_tenant_idem
        UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f37_tenant_created
    ON open_source_jira_plane_ecosystem_federation_links_f37 (
        tenant_id,
        created_at DESC
    );
