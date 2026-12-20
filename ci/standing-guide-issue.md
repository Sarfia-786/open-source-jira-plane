# Standing Engineering & Verification Governance Guide

This repository enforces the 4-layer exact 100% production completion standard on every feature branch and pull request:

1. **Layer 1 — Real Persistence**: Normalized Django ORM models, idempotent PostgreSQL DDL SQL migrations (`CREATE TABLE IF NOT EXISTS`), Django migrations, and live ORM repository classes (zero volatile in-memory Map/dict adapters in production API routes).
2. **Layer 2 — Complete Domain & Real Crypto**: Standard cryptographic primitives (`HMAC-SHA256`, `AES-256-GCM`, `SHA-256`, `hmac.compare_digest`), strict per-tenant isolation, sliding-window circuit breakers, adaptive token-bucket rate limiters (`429`), `Idempotency-Key` deduplication, optimistic locking (`409`), immutable usage ledgers, and CloudEvents/SSE where specified.
3. **Layer 3 — Real App Auth & Dedicated Routes**: Centralized fail-closed `apiserver/plane/core_auth/guard.py` wired to real DB API-key lookup, Django session/WorkspaceMember auth, and validated env secrets (zero spoofable `x-tenant-id`/`x-actor-*` headers, zero hardcoded secrets), with dedicated validated REST routes + exact roadmap slug aliases.
4. **Layer 4 — Mounted Interactive CRUD UI & Regression Tests**: Mounted interactive React 19 / React Router 8 pages under `apps/web/pages/` wired via authenticated `fetch()` plus comprehensive positive and negative regression tests emitting JSON test reports validated by `scripts/ci/verify-pr-evidence.mjs`.

Never use `Closes` or `Fixes` on standing master tracker issues (`#1`, `#87`, `#91`, `#92`). Always reference `Part of #<tracker> (<FEATURE_IDs>)`.
