-- Isolated PostgreSQL DDL for R40-F35 (self-optimizing-autonomous-domain-agent-v2)

CREATE TABLE IF NOT EXISTS
    open_source_jira_plane_autonomous_agent_runs_f35 (
        id UUID PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT 'internal.core.v1',
        event_type TEXT NOT NULL,
        goal TEXT NOT NULL,
        planned_step_count INTEGER NOT NULL,
        executed_step_count INTEGER NOT NULL,
        estimated_tokens INTEGER NOT NULL,
        token_budget INTEGER NOT NULL,
        measured_spinup_ms DOUBLE PRECISION NOT NULL,
        sla_met BOOLEAN NOT NULL,
        plan_sha256 CHAR(64) NOT NULL,
        payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        cloudevent_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_r40_f35_tenant_idem
            UNIQUE (tenant_id, idempotency_key)
    );

CREATE INDEX IF NOT EXISTS idx_r40_f35_tenant_created
    ON open_source_jira_plane_autonomous_agent_runs_f35 (
        tenant_id,
        created_at DESC
    );
