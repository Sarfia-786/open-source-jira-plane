-- Isolated PostgreSQL DDL for R40-F31 (air-gapped-sovereign-docker-helm-bundle)

CREATE TABLE IF NOT EXISTS
    open_source_jira_plane_deployment_release_meta_f31 (
        id UUID PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
        event_type TEXT NOT NULL,
        release_tag TEXT NOT NULL,
        environment TEXT NOT NULL,
        artifact_sha256 CHAR(64) NOT NULL,
        payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_r40_f31_tenant_idem
            UNIQUE (tenant_id, idempotency_key)
    );

CREATE INDEX IF NOT EXISTS idx_r40_f31_tenant_created
    ON open_source_jira_plane_deployment_release_meta_f31 (
        tenant_id,
        created_at DESC
    );
