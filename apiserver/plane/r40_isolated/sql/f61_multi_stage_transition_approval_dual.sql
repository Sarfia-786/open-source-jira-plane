-- Isolated PostgreSQL DDL for R40-F61 (multi-stage-transition-approval-dual-signoff)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_transition_approvals_f61 (id BIGSERIAL PRIMARY KEY, tenant_id TEXT NOT NULL, actor_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, schema_version TEXT NOT NULL DEFAULT 'internal.core.v1', status TEXT NOT NULL DEFAULT 'completed', payload_json JSONB, result_json JSONB, version INTEGER NOT NULL DEFAULT 1, is_deleted BOOLEAN NOT NULL DEFAULT FALSE, digest_sha256 CHAR(64) NOT NULL, audit_checksum CHAR(64) NOT NULL, prev_checksum CHAR(64) NOT NULL, cloudevent_type TEXT NOT NULL, latency_ms INTEGER NOT NULL DEFAULT 0, deleted_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), CONSTRAINT uq_r40_f61_tenant_idem UNIQUE (tenant_id, idempotency_key));

CREATE INDEX IF NOT EXISTS idx_r40_f61_tenant_created
    ON open_source_jira_plane_transition_approvals_f61 (tenant_id, created_at DESC);
