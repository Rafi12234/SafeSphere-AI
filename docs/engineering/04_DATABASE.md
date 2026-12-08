# 04 — PostgreSQL schema, data management and evolution

## Authoritative current schema (not a proposed fresh redesign)

Baseline SQL: [database/SafeSphere_AI_Database_Schema_v1.sql](../../database/SafeSphere_AI_Database_Schema_v1.sql) creates 22 app tables. [0001](../../backend/alembic/versions/0001_baseline.py) is an empty imported-schema stamp; [0002](../../backend/alembic/versions/0002_comment_ingestion.py) adds durable queue, author_display_name and indexes; [0003](../../backend/alembic/versions/0003_comment_attachments.py) adds nullable JSONB attachment_metadata. Current verified production revision: 0003_comment_attachments; 23 app tables + alembic_version. ORM only maps subset. Source SQL plus ordered reviewed revisions are truth, not this conceptual plan.

| Existing tables | Purpose / actual state |
|---|---|
| users, workspaces, workspace_memberships | Account and tenant |
| oauth_states, social_connections | OAuth state, provider and encrypted token |
| social_posts, social_authors, social_comments | Post metadata, scoped author, text/comments and attachments |
| comment_ingestion_jobs | Durable per-post queue and cursor |
| comment_media | Existing asset metadata fields, NOT active binary storage |
| scans, scan_posts, scan_findings | Current simulated scan; future real scan needs separate version-aware workflow |
| incidents, incident_findings | Existing scan-based grouping; expand for continuous monitoring |
| evidence_cases, evidence_items, report_versions | Schema only, no real case/report service |
| ai_model_runs, usage_ledger | Existing basic token/units records; not monetary billing |
| audit_logs, notification_events, moderation_actions | Audit and future notification/moderation records |

### Core current keys and relationships

workspace -> connection -> post -> comment; comment may reference author and parent comment. Scoped composite FKs protect workspace/connection/post; all API access must also authorize. Unique connection/provider post; partial unique (connection_id,provider_comment_id) and (connection_id,provider_author_id) where provider ID non-null. Never synthesize missing author ID. Current comment fields: id UUID, workspace_id, connection_id, post_id, author_id nullable, parent_comment_id nullable, provider_comment_id, comment_text, author_display_name, attachment_metadata, content_type (text/image/gif/video/mixed/unknown), language_hint, permalink, published_at, captured_at, source_status, is_demo, created_at. Existing parent field is not populated reliably by current worker. Current media table has comment_id, workspace_id, media_type, source_url, storage_key, MIME, size, duration, SHA-256, captured/retention timestamps. Extend, don't create redundant second comment-media table.

## Proposed schema evolution (requires reviewed SQL, not yet applied)

Each entity below has UUID PK or documented composite key, workspace scope except approved public policy/pricing catalog, created/updated timestamps and appropriate FK/delete semantics. Use UTC TIMESTAMPTZ, BIGINT counters, NUMERIC/Decimal money. Add constraints after backfill/check; define precise physical DDL in PR.

| Entity / action | Required columns or logical key | Invariant |
|---|---|---|
| Extend social_posts | monitoring status, reported count timestamp | reported count not authoritative accessible count |
| post_sync_state (new) | post/workspace/connection unique; mode, watermark, cursor, coverage, last success, next due, generation, error, counters | separate historical checkpoint from incremental watermark |
| Extend social_comments | first_seen,last_seen, provider_updated_at if available, parent_provider_id, content_hash, current_version, availability/deletion time | no downgrade by stale event; preserve nullable source fields |
| comment_versions (new) | comment_id, version, text snapshot, attachment fingerprint, context/provenance, captured_at, retention_until | immutable necessary revisions; unique comment+version; do not keep all edits forever |
| Extend social_authors | scoped provider ID, availability, last_verified, permitted avatar ref, manually verified URL/provenance/time/reviewer | no guessed URL, no name-only linkage |
| media_assets (new) | workspace, SHA-256, object key, MIME, size, width/height/duration, processing status, capture quality, retention | unique within authorized scope by hash; private object references |
| Extend comment_media | asset_id, comment_version, attachment slot/key, provider target/type, download state, error/next retry | one occurrence reference per version/attachment; no lost provenance |
| media_derivatives (new) | asset, kind, processor version, parameters hash, storage key/hash/time | idempotent extraction; retain only needed derivatives |
| webhook_events (new) | provider, connection/event key, payload ref/hash, signature status, observed time, retry state | verify before durable ACK; dedup; minimized retention |
| outbox_events (new) | workspace, type, aggregate ID/version, event key, payload refs, attempts, available_at, lease, dispatched_at | same txn as source update; unique event key |
| analysis_jobs (new) | workspace, comment/version, context hash, stage, policy/model config, priority, lease/retry, budget reservation | idempotent work key; no raw prompts in queue |
| analysis_results (new canonical per-stage results) | comment/version, context hash, model/prompt/policy/extractor versions, labels, severity, coverage, reason, run_id | reusable result independent of scan; scan_findings becomes per-scan reviewed projection |
| Extend ai_model_runs | provider call IDs, input/output unit details, result status, provider batch IDs | track actual calls, not just logical jobs |
| Extend incidents/incident_findings | continuous scope or new monitored incident projection; type/time/group key; reviewer state | preserve current scan FK contract until migration; no cross-tenant or name-only groups |
| post_statistics (new) | workspace/post, counts by source/analysis/label/coverage, updated_at | idempotent deltas and reconciliation |
| policy_sources/source_versions/chunks (new) | issuer URL, language, effective/repeal dates, hash, reviewer, source section/page, text/embedding version | only approved corpus retrieved |
| Extend evidence_cases/items/report_versions | snapshot version, provenance, hash manifest, state and immutable rendered artifact | original captured bytes distinct from derived output |
| report_approvals, delivery_attempts (new) | actor, report hash, recipient, attachment hash, expiry, status/idempotency/receipt | approval invalid on any package change |
| message_links/inbox/conversation_turns (new) | verified binding, event ID, state, expiry, permitted context refs | no secret/PII in logs, dedup |
| model_registry/pricing_catalog/cost_events/budget_reservations (new) | immutable price/version and provider request, measured units, Decimal amounts, reconciled status | actual charges once, spend reservation atomic |
| invoices/invoice_lines/payment_events (later) | accounting and correction refs, provider event key | immutable auditable ledger |
| retention_policies/deletion_jobs (new) | scope, retention class, expiry, workflow state, legal/provider exception | purge DB, storage, cache, search, backups per policy |

## Transactions and indexes

Upsert page and outbox/checkpoint atomically. On conflict update only authoritative newer observed fields; if missing from a response, distinguish unknown from removed; don't blindly overwrite valid provenance. Compute canonical content fingerprint excluding expiring signed URL parameters; media binary hash after download. For revisions/context, new analysis job only if fingerprint/version changes. Race between webhook and backfill resolved with provider ordering where supported, reconciliation otherwise. Distinguish fetched rows/unique/new/changed/unavailable; current comments_fetched is processed/upsert count, not guaranteed unique.

Retain current partial unique keys and scoped FKs. Add measured composite indexes for tenant/post timeline (published_at DESC NULLS LAST, id DESC with compatible cursor semantics), tenant/author/time, review filters, active job due time, outbox pending, expiry. Use cursor tuple including null strategy, not OFFSET; current UUID keyset is safe but not chronological. Example target SQL:
```sql
CREATE INDEX ix_comments_post_timeline ON social_comments
(workspace_id, post_id, published_at DESC NULLS LAST, id DESC)
WHERE is_demo = false;
```
Proposed only; validate query plans. Avoid indexing entire JSON unnecessarily; no Base64/video in DB. Read summaries from aggregate rows, reconcile exact counts asynchronously. Track vacuum/analyze, WAL, index growth, connection limits and queue bloat; partition only with evidence and plan to preserve global dedupe/FKs. Shared DB + tenant scoping initially; consider RLS with tested pool/session context later.

## Schema change procedure (owner prefers direct SQL)

1. Identify exact database/branch and current revision; inspect actual columns/indexes/constraints, count data and back up. Never rerun baseline SQL on existing DB.
2. Author reviewed versioned SQL and equivalent manual Alembic revision for repeatable clean CI. No autogenerate/create_all; apply additive changes first, backfill boundedly, validate constraints/indexes, then flip feature flag.
3. Production: direct reviewed SQL transaction through Neon or later PG. Guard expected prior version and schema; apply equivalent DDL; update alembic_version only after verification in transaction. Concurrent index DDL has separate nontransactional procedure; do not put it in a transaction. Stop workers if necessary; no silent destructive changes.
4. Verify version, counts, constraints, integration smoke; record evidence. Roll forward or restore with owner approval. Fresh DB: import baseline once, stamp 0001 and apply revisions (or equivalent ordered reviewed SQL); never stamp head over missing DDL.
5. Provider migration: backup/export or replication, schema extensions/collation/roles, checksums and counts, read/write smoke, cutover and rollback. No hardcoded Neon APIs in business logic.

## SS-008 physical schema update (0004; live application pending)
[Reviewed DDL](../../backend/alembic/versions/0004_comment_versions.sql) and equivalent [migration](../../backend/alembic/versions/0004_comment_versions.py) add first/last observation, provider parent reference, content fingerprint/version; scoped post_sync_state, immutable comment_versions, pending outbox_events, job new/changed/unchanged counters and timeline/parent indexes. Legacy jobs have NULL breakdown (unknown), existing real comments version 0 until reobserved; no mass rewrite. Stable target ID or normalized media resource path excludes rotating signatures; not a binary hash. Only final current version emits an event for legacy initialization. History cursor remains separate from future incremental state. Parent capture uses optional FACEBOOK_COMMENT_PARENT_FIELD_ENABLED after real Graph verification; no guessed parent. No dispatcher/AI, delta sync, automatic erasure or external calls introduced. Stop old processes before applying 0004; all versions/outbox written transactionally with cursor. Downgrade destructive history is deliberately refused; use reviewed forward fix or approved restore. Backfill and indexes require measured maintenance window on large DBs.

SS-009 [0005_comment_filter_index.sql](../../backend/alembic/versions/0005_comment_filter_index.sql) adds scoped content-type chronological index. Apply 0004 then 0005 before restarting latest code; use backup, expected prior revision guards and verified SQL. Both migrations CI-tested on disposable PG, live deployment pending.

SS-010 0006 auth sessions and data lifecycle, SS-043 0007 author cache, SS-006 0008 shared hashed Meta budget buckets (next allowed/cooldown/usage/counters) are additive reviewed SQL files adjacent to migration code. Live 0006 and 0007 applied directly with backup and counts verified; 0008 runtime activation follows CI and manual SQL verification.
