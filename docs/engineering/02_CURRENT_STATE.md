# 02 — Current implementation and evidence

Snapshot: 2026-12-07, inspected code baseline `64338e179262e084ed57488dfeea9027a48dc3ba`. User confirmed local multimodal retrieval after the video-streaming fix. Runtime observations apply to the team-owned Page, not arbitrary customers.

| Feature | Status | Evidence / limitation |
|---|---|---|
| Auth, workspace, cookie session | CODED/TESTED, local app in use | auth.py, security.py, memberships; full target RBAC/step-up pending |
| Facebook Login for Business | VERIFIED limited | team-authorized Page, encrypted token, config_id, one-time state, Page select/disconnect |
| Real published posts | VERIFIED limited | posts.py, cached post rows |
| Text and replies | VERIFIED limited | comments.py uses Graph filter=stream; parent-link capture not verified |
| Tester display name and provider author ID | VERIFIED API | Same tester ID across two posts; likely Page scoped, no cross-Page inference |
| Tester avatar | VERIFIED API only | direct author query returned picture; automatic app capture/cache not implemented |
| Public profile URL | PARTIAL | user manually supplied matching tester link; API omitted link; no stored verification UX yet |
| Image and GIF comments | VERIFIED local | user confirmed rendering; metadata parser + GIF fallback |
| Video | VERIFIED local per user after PR 11 | video_inline media.source direct MP4, 15s example; authorized same-origin streaming; no permanent file or frame analysis |
| Direct comment permalink | VERIFIED API / CODED UI | Meta provided links |
| Schema 0003 | VERIFIED production Neon | direct SQL on 2026-12-07; backup ready, 24 tables including alembic_version |
| Durable queue and worker | CODED/TESTED | worker leases, SKIP LOCKED, upsert, cursor + rows in one txn, retries; feature disabled by default, live real ingestion not yet verified |
| Stored viewer | CODED/TESTED | keyset UUID pagination; not main data source |
| Full demo scans | DEMO | 18-second scripted scan, fictional rows; not real AI |
| Dashboard / cases / reports | PARTIAL / DEMO | UI shell, fixtures and existing demo routes; real workflows pending |
| Incremental webhooks / rate governance | TODO | worker has local pacing, no distributed budget/inbox |
| Permanent media and object storage | TODO | attachment JSON and CDN streaming only |
| A1–A5, MCP, legal RAG | TODO | no real agents/models, no RAG/MCP endpoints |
| Messaging, exact-version approval/delivery | TODO | tables/design only |
| Billing | TODO | initial usage tables are not real monetary ledger |
| 500K–1M benchmark | TODO | design goal, no measured proof |
| Public Meta launch | EXTERNAL/deferred | production scopes/app review/verification not complete |

## Verified database change

Production project on Neon, branch production, database neondb. 0001 baseline lacked queue table and author_display_name. Direct transaction applied 0002 and 0003 equivalent DDL; verified queue's 18 columns, indexes, foreign keys and constraints; nullable attachment_metadata JSONB and author_display_name TEXT; version 0003_comment_attachments. Backup branch named backup-before-comment-ingestion-0003. Before/after counts matched: 2 users, 2 workspaces, 4 connections, 10 posts, 30 comments, 5 authors. Jobs were 0 at verification; these historical counts do not imply current counts or live real ingestion. No credentials in docs. Verify correct DB/branch before future changes.

## Code map

- backend/app/main.py: FastAPI router inclusion/origin guard/health; config.py/db.py settings and SQLAlchemy.
- auth.py/security.py, facebook.py/facebook_service.py: account/session, workspace context, OAuth and Graph transport.
- posts.py/posts_service.py: cached Page posts; comments.py: live fetch, attachment normalization, ticket issuance and authorized stream route; video_stream.py: encrypted short-lived ticket and validated bounded CDN byte-range streaming.
- ingestion.py: enqueue/status/stored comments; ingestion_worker.py: durable one-page work cycle. It updates existing rows unconditionally, lacks content versions, parent linkage, change-event outbox, shared throttling and immutable evidence. Cursor guard is 20,000 pages/job; a limit failure is incomplete, not full coverage. Live UI max 100 API pages per bulk click, accumulates comments.
- models.py: subset ORM; original SQL includes additional future tables. migrations 0001/0002/0003. Do not autogenerate or create_all.
- scans.py/scan_demo.py: fake scan service. frontend/src/app/{dashboard,posts,scans,cases,reports,settings}: product shell; SelectedPostComments.tsx (live), PersistentCommentsPanel.tsx (saved), CommentContent.tsx (media).
- frontend/src/lib/api: client, adapters, hooks and generated types. Check OpenAPI freshness when adding endpoints.
- CI uses PostgreSQL 16 disposable DB, manual baseline/migrations, pytest and Next.js build. PRs #9, #10, #11 merged after backend/frontend CI passed. Recheck latest main status before new work.

## Next

Implement [SS-002–005 then SS-006–011](16_IMPLEMENTATION_PLAN.md). Existing schema verified, but ingestion not activated/verified. Do not claim data-first UX or full AI system complete.

## 2026-12-08 update
Local SS-002 preflight and worker startup verified (PR #13); enabled flag and completed ingestion verified by Neon: 1 completed job, 7 real comments, 0 duplicate groups, 3 attachment records, 7 author links and permalinks. User confirmed saved viewer after refresh; no second live job independently observed. SS-008 adds 0004 versioning/state/outbox in code; production remains 0003 until reviewed manual migration and smoke. No hosted worker or public release verified.

SS-009 code: primary saved comments, scoped selected-post status, chronological media filter and bounded pagination; live diagnostic explicit and bounded. Requires 0004 and 0005 manual migrations; not independently verified in user's browser yet. Meta historical refresh remains explicit until incremental sync.
