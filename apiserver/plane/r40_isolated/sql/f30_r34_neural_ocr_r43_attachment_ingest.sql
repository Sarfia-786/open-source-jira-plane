-- Isolated PostgreSQL DDL for R40-F30 (r34-neural-ocr-r43-attachment-ingestion)

CREATE TABLE IF NOT EXISTS open_source_jira_plane_ocr_extraction_jobs_f30 (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    schema_version VARCHAR(64) NOT NULL DEFAULT 'contracts.pdf.ops.http.v1',
    payload_hash VARCHAR(64) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    audit_checksum VARCHAR(64) NOT NULL,
    prev_checksum VARCHAR(64) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    degraded_fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ NULL,
    created_by VARCHAR(128) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_r40_f30_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_r40_f30_tenant_created
    ON open_source_jira_plane_ocr_extraction_jobs_f30 (tenant_id, is_deleted, created_at DESC);
