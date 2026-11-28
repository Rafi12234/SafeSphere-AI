# 07 — Database Schema: Exact Existing Tables, Owners, Queries and Meaning

**Authoritative source:** [`database/SafeSphere_AI_Database_Schema_v1.sql`](../database/SafeSphere_AI_Database_Schema_v1.sql) defines **22 tables**; [`0002_comment_ingestion`](../backend/alembic/versions/0002_comment_ingestion.py) adds the 23rd table, `comment_ingestion_jobs`, plus `social_comments.author_display_name` and index, **only when applied**. This file documents the schema rather than replacing the original SQL. Original schema has composite FKs/unique indexes and checks; read real DDL before writing migrations.

## Existing 22-table inventory

| # | Table | Important stored columns | Why it exists / responsible service |
|---|---|---|---|
| 01 | `users` | UUID, unique lowercased email, password hash, name, active/email-verified timestamps | M1 authentication; passwords hashed, never plaintext |
| 02 | `workspaces` | UUID, owner, timezone, status, timestamps | Billing/isolation parent, not a Page |
| 03 | `workspace_memberships` | composite workspace/user PK, role, status, join date | Authorization/RBAC, role should be checked server-side |
| 04 | `oauth_states` | hash, user/workspace, provider, expiry/consumed | One-use Meta CSRF state; no raw OAuth codes stored |
| 05 | `social_connections` | workspace/provider/Page ID/name, status, scopes, capabilities JSONB, **encrypted Page token**, expiry/sync | M2 integration; selected Page currently recorded in capabilities |
| 06 | `social_posts` | connection, provider post ID, caption, media thumbnail, permalink, publish date, count, demo flag | M2 Page published posts; unique `(connection_id, provider_post_id)` |
| 07 | `social_authors` | provider author ID nullable, display/username/avatar, identity_quality, demo flag | M2 commenter identities; provider ID may be missing; unique partial `(connection_id, provider_author_id)` |
| 08 | `social_comments` | post/connection/workspace, provider comment ID, author ID nullable, parent ID, text, type/language/permalink, publish/capture timestamps, availability, demo flag | High-volume content; unique partial `(connection_id, provider_comment_id)`; nested parent FK scoped to same post |
| 09 | `scans` | workspace/connection, creator, simulated/ai_assisted mode, status, estimated/processed counts, dates/failure | Job-level scan record; current API uses simulated only |
| 10 | `scan_posts` | scan + post + tenant/connection | Captures selected post set and tenant consistency |
| 11 | `scan_findings` | scan/comment/post, labels, severity, language, reason/explanation, source type, model/confidence, review state | A1/A2 findings: source type must distinguish demo_fixture/ai/human; unique `scan_id,comment_id` |
| 12 | `incidents` | scan/optional author, type/status/max severity, counts, summary, demo, times | A3 clusters / human-review queue; current results demo |
| 13 | `incident_findings` | incident/finding IDs plus workspace/scan/connection | Evidence linking with integrity-scoped FKs |
| 14 | `audit_logs` | workspace, actor, event, object refs, JSONB metadata/time | Security/compliance trail; avoid tokens/comment text in metadata |
| 15 | `comment_media` | comment, type, source URL, storage key, MIME/size/hash/duration, retention, demo | A2 media attachments; storage key references private object store |
| 16 | `ai_model_runs` | scan/comment, agent role, provider/model/version/prompt, status, input/output tokens, estimated USD, error/metadata | M3 inference attribution and cost foundation; **not a complete invoice ledger** |
| 17 | `evidence_cases` | workspace/incident, creator, title/summary/status | M4 reviewed case lifecycle |
| 18 | `evidence_items` | case/comment/media, origin, snapshot/permalink/object key/hash/retention | Factual provenance; no fake 'proof' of wrongdoing |
| 19 | `report_versions` | case, version, text/object storage/hash, status, creator/approver/time | A4 immutable report revisions; approval metadata |
| 20 | `notification_events` | workspace/case/channel/event/status/provider msg ID/times | Telegram/WhatsApp/email/in-app notifications |
| 21 | `moderation_actions` | comment/connection, proposed/approved/execution and provider response | Reserved for controlled moderation; **not an implemented Meta writer** |
| 22 | `usage_ledger` | workspace/scan, metric, source key, units, credits, recorded | Current unit/credit metering placeholder; **not complete actual USD billing** |

## Added by migration 0002 — deployed status UNVERIFIED

`comment_ingestion_jobs`: `id`, `workspace_id`, `connection_id`, `post_id`, `created_by`, status, `next_cursor`, pages/comments fetched, attempts/retry_count, `available_at`, `lease_until`, `lease_owner`, `last_error`, timestamps. Composite post FK enforces same tenant/connection; partial unique index only permits one active job per workspace/post. Claim index favors due queued work.

`social_comments.author_display_name` nullable preserves a display name when provider author ID is absent. `ix_social_comments_real_post_keyset` indexes `workspace_id,post_id,id` only where `is_demo=false`; makes bounded persisted-comment reads practical, **not chronological**.

## Exact stored-data semantics

**Real content:** `social_posts.is_demo=false`, `social_comments.is_demo=false`, `social_authors.is_demo=false`; from authorized Meta responses (may have missing fields). **Synthetic content:** `is_demo=true` and source IDs with `demo:` prefix, created by simulated scan; must never be exported as factual evidence.

**Comments:** original `source_status` choices `available,deleted,unavailable,unknown`; current worker upserts `available` and does **not yet** reconcile deleted/edited statuses. `captured_at` last capture, not guaranteed original authorship.

**Findings:** `source_type` constrained to `demo_fixture,ai,human`. Confidence nullable and must be calibrated, not invented. `scan_findings` allows one finding per comment per scan; multi-agent evaluations go to `ai_model_runs` or new normalized run table with clear versioning.

**Incidents:** author FK nullable; repeated abuse grouping cannot rely on display names alone. No automatic guilt labels. **Reports:** `report_versions.status` draft/pending_review/approved/superseded in original SQL; approval time/name is **not** enough for final external delivery (need package hash+recipient authorization).

## Index and performance basics

Original relevant indexes include `idx_posts_connection_date`, `idx_comments_post_date`, `idx_comments_author_date`, `idx_scans_workspace_date`, `idx_findings_scan_filters`, `idx_evidence_items_case`, `idx_usage_workspace_time`. Search indexes and time-sorted tenant keyset indexes should be added based on measured query plans. Do not assume a new `workspace_id` index is adequate if a hot query primarily filters `post_id` and date.

## Ownership and data lifetime

| Data | Authoritative writer | Primary reader | Removal/retention rule to implement |
|---|---|---|---|
| Users/memberships | M1 auth API | every service via RBAC | verified account deletion, membership revocation |
| Page tokens / scopes | M2 OAuth | authenticated connector worker only | clear on disconnect; handle provider revocation; backups/rotation |
| Post/comment/author | M2 ingestion | M3 AI, M4 evidence, M5 paginated UI | reconcile lost access and deletion; policy-based retention |
| AI runs/findings | M3 workers | M4/M5 and billing | retain model/prompt version with reviewed evidence |
| Incidents/cases/reports | M3/M4 domain | M5, owner, audit | case retention and legal hold decisions require counsel |
| Policy source/chunks | M4 policy indexer (new tables) | RAG/MCP | document version/supersession/reindex |
| Monetary ledger | M1 billing (new tables) | M5 billing UI | immutable correction events; scoped export/accounting |
| Notifications/delivery | M2/M1 adapters | owner and auditor | provider data minimization and verified deletion |

## Rules for schema extension

Make reviewed Alembic SQL migrations; keep the composite tenant FKs and unique constraints; use `BIGINT` for 1M+ counters, `NUMERIC` for money, versioned enum/check changes, and `timestamptz` UTC. Use signed object storage references, not permanent public URLs. Add tests that try cross-tenant foreign keys and duplicate provider IDs. Never copy real private Facebook content into test fixtures.

For proposed new entities and exact lifecycle see [08](08_DATA_LIFECYCLE.md); for AI finance see [17](17_COSTS_BILLING.md). Do not assume a table exists merely because this file names it.
