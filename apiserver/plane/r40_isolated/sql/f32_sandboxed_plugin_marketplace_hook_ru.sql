-- Isolated PostgreSQL DDL for R40-F32 (sandboxed-plugin-marketplace-hook-runtime)

CREATE TABLE IF NOT EXISTS
    open_source_jira_plane_installed_extensions_f32 (
        id UUID PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
        event_type TEXT NOT NULL,
        extension_key TEXT NOT NULL,
        extension_version TEXT NOT NULL,
        manifest_sha256 CHAR(64) NOT NULL,
        enabled BOOLEAN NOT NULL DEFAULT TRUE,
        payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_r40_f32_tenant_idem
            UNIQUE (tenant_id, idempotency_key)
    );

CREATE INDEX IF NOT EXISTS idx_r40_f32_tenant_created
    ON open_source_jira_plane_installed_extensions_f32 (
        tenant_id,
        created_at DESC
    );
