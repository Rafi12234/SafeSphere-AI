# 08 — Data Lifecycle, Migrations, Storage Classes and Integrity

## Ingest → normalize → process → review → retain/delete

```text
Meta authorized Page
 -> Graph batch (no raw token in browser)
 -> content normalization and source metadata
 -> social_posts / social_comments / social_authors
 -> content_revision + outbox event (PLANNED)
 -> AI worker -> ai_model_runs and scan_findings
 -> incidents and human annotations
 -> evidence_cases/items + PDF object storage
 -> report_versions + approval event
 -> final delivery attempt OR manual export
 -> retention clock / verified user request / erasure/audit policy
```

### What is saved where?

| Storage | Present use / target use | Reason |
|---|---|---|
| Neon PostgreSQL (existing) | users, workspaces, membership, encrypted tokens, post/comment text+metadata, job queue, scan and demo findings, audit | relational integrity, searchable metadata, transactions, keyset reads |
| Neon PostgreSQL (planned additions) | content revisions/outbox, model router config, prices/cost ledger, billing, policy sources/chunks/vector index, approvals/delivery attempts, chat bindings | structured records and searchable references |
| Encrypted private object storage (planned) | permitted media, screenshots/exports, generated PDF, evidence bundle, report HTML, verification artifacts where allowed | large binary objects; signed short-lived download URLs, hashes |
| Secret manager/Render environment | DB password, encryption key, Meta app secret, provider keys, messaging tokens | do not persist plaintext in Git/DB/browser |
| In-memory worker processes | temporary decrypted token, model payload, small API batch | ephemeral; never retain entire million-comment dataset in RAM |
| Logs/metrics | request IDs, counts/status/errors, redacted tracing | **never** full comment text, provider tokens, user passwords or evidence |

## A transaction rule for ingestion

Within **one DB transaction**: write/update up to 100 normalized comments, optional authors, cursor, progress and outbox intent. If transaction fails, cursor must not advance. If Graph call must retry after crash, unique `(connection_id,provider_comment_id)` permits idempotent replay.

Current `ingestion_worker.py` implements atomic content+cursor upserts, but **outbox/events, incremental revisions, deletion reconciliation** remain planned. Current `comments_fetched` is processed count, not distinct inserts; fix before billing or coverage statements.

## Proposed new DB additions — not in source yet

| Proposed entity/table | Minimum columns | Relation/invariant |
|---|---|---|
| `comment_revisions` | workspace, comment, provider_revision/content_hash, captured_at, change_kind, redacted_snapshot | append-only versions; support source changes, not invented immutable Facebook history |
| `ingestion_checkpoints` (if beyond current jobs) | workspace, connection, post, sync_watermark, last_full_scan, api_page_state, last_error | distinguish full backfill vs incremental |
| `outbox_events` | event_id, workspace, aggregate_id/version, type, payload_ref, available_at, processed_at | atomic intent with DB write, deduped consumers |
| `ai_jobs` | workspace, scan, comment+version, pipeline+role, status, lease, attempts, limits, error | separate from ingest queue |
| `policy_sources` | issuer, canonical URL, title, country, language, effective/repeal dates, version hash, verified_by/time | approved primary-source register |
| `policy_chunks` | source/version, section path, clean text, embedding, tsvector, metadata, status | hybrid RAG with citations |
| `pricing_catalog` | provider/model/region/mode, effective dates, rates, units, currency, version | historical price snapshot |
| `cost_events` | workspace, user, agent, job, provider_request, usage dimensions, direct cost, rate snapshot, status | idempotent immutable money entries |
| `budget_reservations` | workspace/job, max allowance, reserved amount, settled amount, status | prevents runaway spend |
| `invoices` / `invoice_lines` | workspace, period, net direct cost, markup, taxes/fees, FX and status | accounting output |
| `message_links` | workspace/user/channel/provider identity hash, verified_at, revoked_at | secured Telegram/WhatsApp linkage |
| `approval_events` | case/report version, package_hash, recipients, attachments hash, approver, auth context, timestamp | exact approval; invalidate on edit |
| `delivery_attempts` | approval, idempotency key, channel, destination registry ID, status, provider receipt, attempt | do not equate sent with accepted |

Names are proposals. Review composite FK/ownership and access policies BEFORE migration; ensure new tables have `workspace_id` where applicable.

## Privacy: minimization and consent

- Store only fields actually returned under granted Page scopes. Do not reconstruct missing IDs or hidden/deleted content.
- Scrutinize whether all author display names and raw texts need retention; mask by default; offer export/deletion path.
- Distinguish consent by Page administrator from individual commenters' privacy rights and platform policy obligations; obtain appropriate legal review.
- Do not retain raw model prompts/responses with personal data in generic log files. Keep only needed structured output and secure evidence.
- Policy/RAG corpus may contain third-party text; document rights, issuer, effective date and version.

## Retention and erasure (policy not yet determined)

Propose *configurable* retention windows per data class after legal/policy review, rather than inventing statutory durations. Workflow: verified request -> identify scope -> block new jobs -> revoke and clear tokens -> cancel pending work -> delete/crypto-shred comments/media/evidence subject to justified legal hold -> update search indexes/caches/vector embeddings -> record sanitized audit tombstone -> verify backups expire per policy. Preserve only permitted accounting and legal obligations; document exceptions.

Current disconnect **clears local credential but does not necessarily erase stored comments/posts**. Current privacy page uses email-based manual deletion. This must be resolved before public release.

## Migrations / staging / recovery

1. Export/backup Neon; verify restorability.
2. Inspect current `alembic_version` (source baseline is empty `0001`); compare physical tables and constraints.
3. Validate reviewed forward migration on disposable PostgreSQL and staging copy with existing data.
4. Record exact migration revision, affected indexes, expected lock time and reversible steps.
5. Deploy code backward-compatible with old schema; run upgrade; only then enable feature flag.
6. Test tenant isolation and source recovery; monitor query plans/worker status.
7. Roll back feature flag first; **avoid unsafe destructive DB downgrades** when data is present.

**Do NOT run original SQL or `Base.metadata.create_all` on an existing production database.** Autogenerate is disabled for good reason; include a manual DDL review.

## Data-quality counters

Track at least: provider records returned, valid normalized, inserted first-time, updated, unchanged, unavailable/removed, author IDs present, parent resolution status, AI eligible, AI succeeded/skipped/failed, rejected due to policy. Define exact counter semantics in DB contract; never use `comments_fetched` alone as a unique count.

## Access patterns

For millions of rows, never `SELECT *` to build a report. Use aggregate SQL, stable keyset `(published_at,id)` with consistent null handling, finite page sizes, per-workspace/per-post composite indexes and snapshot-style report queries. Store aggregates or materialized counters when expensive; reconcile them to primary rows.
