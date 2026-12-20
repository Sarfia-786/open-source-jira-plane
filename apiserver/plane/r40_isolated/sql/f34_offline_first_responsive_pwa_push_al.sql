-- Isolated PostgreSQL DDL for R40-F34 (offline-first-responsive-pwa-push-alerts)

CREATE TABLE IF NOT EXISTS
    open_source_jira_plane_mobile_sync_cursors_f34 (
        id UUID PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
        event_type TEXT NOT NULL,
        device_id TEXT NOT NULL,
        cursor_token TEXT NOT NULL,
        cursor_sha256 CHAR(64) NOT NULL,
        payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_r40_f34_tenant_idem
            UNIQUE (tenant_id, idempotency_key)
    );

CREATE INDEX IF NOT EXISTS idx_r40_f34_tenant_created
    ON open_source_jira_plane_mobile_sync_cursors_f34 (
        tenant_id,
        created_at DESC
    );
