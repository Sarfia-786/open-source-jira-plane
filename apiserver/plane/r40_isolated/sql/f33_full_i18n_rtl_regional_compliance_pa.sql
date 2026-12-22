-- Isolated PostgreSQL DDL for R40-F33 (full-i18n-rtl-regional-compliance-pack)

CREATE TABLE IF NOT EXISTS
    open_source_jira_plane_i18n_override_bundles_f33 (
        id UUID PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
        event_type TEXT NOT NULL,
        locale TEXT NOT NULL,
        bundle_version TEXT NOT NULL,
        bundle_sha256 CHAR(64) NOT NULL,
        payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_r40_f33_tenant_idem
            UNIQUE (tenant_id, idempotency_key)
    );

CREATE INDEX IF NOT EXISTS idx_r40_f33_tenant_created
    ON open_source_jira_plane_i18n_override_bundles_f33 (
        tenant_id,
        created_at DESC
    );
