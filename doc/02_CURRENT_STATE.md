# 02 — Evidence-Based Current Implementation Audit

**Snapshot:** `main` commit `9e3fed1d36e1dc3409bb26c00d9cdb6dbda30b33` (2026-11-28). Re-audit after merges. **No direct Render/Neon live database inspection was performed for this snapshot.**

## Status key

- **WORKING (limited):** observed on team's authorized real Facebook Page; not public onboarding.
- **CODED/TESTED:** implementation is present and tests/build checked; production may not be activated.
- **PENDING LIVE:** requires deployment/migration/worker verification.
- **DEMO ONLY:** fictional scripted behavior.
- **PLANNED:** absent or not end-to-end.
- **EXTERNAL:** permission/verification or official service decision.

## Verified code-to-status matrix

| Subsystem | Status | Source evidence | Next gate |
|---|---|---|---|
| Next.js 16/React 19, Tailwind frontend and API proxy | CODED/TESTED | `frontend/package.json`, `next.config.ts`, `frontend/src/app/` | E2E/auth hardening |
| FastAPI + PostgreSQL + migrations | CODED/TESTED | `backend/app/main.py`, `db.py`, `backend/alembic/` | Production migration/backup |
| Account creation, login, workspace and HTTP-only cookie | CODED/TESTED | `auth.py`, `security.py`, `models.py` | MFA/verification/session controls |
| Meta Login for Business, encrypted Page token | WORKING (limited) | `facebook.py`, `facebook_service.py`; earlier successful real Page connection | Public Advanced Access remains blocked |
| Authorized Page published-post pagination | WORKING (limited) | `posts_service.py`, `posts.py` | Incremental sync/webhooks |
| Read real selected post comments | WORKING (limited) | `comments.py`, `SelectedPostComments.tsx`; user tested on own Page | Large-page/error handling |
| Neon persistent real-comment schema and job API | CODED/TESTED | `0002_comment_ingestion.py`, `ingestion.py`, `models.py` | Apply migration on live DB |
| Separate durable Graph ingestion worker | CODED/TESTED | `ingestion_worker.py`, integration tests | Deploy a continuously running Render worker |
| Stored-comment UI and API | CODED/TESTED | `PersistentCommentsPanel.tsx`, `GET /ingestion/posts/{uuid}/comments` | Flag on + live smoke tests |
| Simulated 18-second scan and metrics | DEMO ONLY | `scans.py`, `scan_demo.py` | New real AI scan pipeline |
| Cases | DEMO ONLY | `frontend/src/app/cases/page.tsx` uses `INITIAL_CASES` local state | Case CRUD backend |
| Reports/PDF | DEMO ONLY | `frontend/src/app/reports/page.tsx` triggers 'PDF (Simulated)' toast | Real PDF/versioning |
| A1 text / A2 visual / A3 incidents / A4 reports / A5 copilot | PLANNED | No real model invocation/agent orchestrator identified | AI queue/evals |
| Bangladesh hybrid RAG | PLANNED | No indexed policy corpus/retriever | Verified source pipeline |
| Custom MCP servers | PLANNED | No server implementations | Typed tool permissions |
| Telegram/WhatsApp | PLANNED | No bot/webhook transport | Identity/linking/protocol approvals |
| Monetary agent cost ledger + 30% markup | PLANNED | Existing `ai_model_runs`/`usage_ledger` do NOT implement money billing | Ledger/pricing/invoice |
| Public unrelated Page-owner authorization | EXTERNAL | Meta verification/App Review history; app-role only confirmed | Meta approvals |

## Precise current endpoints

`GET /health`, `GET /health/db`; `/auth/register|login|logout|me`; `/facebook/connect|callback|connection|select-page|demo-connect`; `/posts`, `POST /posts/sync`, `GET /posts/{uuid}/comments` (live Meta, not stored); `POST /ingestion/jobs`, `GET /ingestion/jobs`, `GET /ingestion/jobs/{uuid}`, `GET /ingestion/posts/{uuid}/comments` (stored); `POST /scans`, `GET /scans`, `GET /scans/{uuid}` (fictional demo only). Full contracts: [19](19_API_CONTRACTS.md).

## Specific debt identified in source

1. `COMMENT_INGESTION_ENABLED` defaults to false; has not been proven true on production; `0002` migration/worker activation pending verification.
2. `SelectedPostComments.tsx` collects many Graph pages into client state, which is **not** a million-comment UX; use stored server pagination.
3. `ingestion_worker.py` does one Graph page per transaction and leases work, but lacks a shared per-Page/app rate governor, usage-header pacing, incremental edit/deletion reconciliation and DLQ/operator tooling.
4. Ingestion `comments_fetched` increments by page deduped IDs, **not distinct new rows**, even if already in database. Design separate counters.
5. `/ingestion/posts/{uuid}/comments` uses UUID keyset (stable, bounded), not published-time order; no comprehensive search/filters yet.
6. The comment viewer returns optional author display names; provider ID can be absent. Never infer repeat-account identity.
7. `/posts` uses OFFSET for post pagination, acceptable for current tiny post dataset but target larger use should be reviewed.
8. DB ORM maps some but not all of original 22 tables. `backend/alembic/env.py`: `target_metadata=None`; **no autogenerate**.
9. `/scans` still seeds fictional findings; dashboard metrics and reports represent demo, regardless of real Page comments.
10. `/cases` state is local; `/reports` report content hardcoded and PDF export simulated.
11. Security hardening remains: strict server-side authorization, CSRF across writes, account recovery/verification, session revocation, secret rotation and detection/logging.
12. No load test at 500k/1M actual records; Meta API visibility and quotas are independent limitations.
13. Earlier README includes some literal `\\n` artifacts from prior edits: housekeeping/docs quality issue, not production behavior.

## Completed CI evidence (not live proof)

Previous PR #5 (real comment viewer) and PR #6 (durable ingestion) passed automated backend/PostgreSQL integration and Next.js build before merge. No verified deployment or live Neon migration evidence in this audit. A new developer must record **deploy commit, migration revision, worker health, live test post ID redacted, counts and outcome** in the status board after independent testing.

## Source pointers

[Backend app](../backend/app/), [original 22-table SQL](../database/SafeSphere_AI_Database_Schema_v1.sql), [migrations](../backend/alembic/versions/), [ingestion runbook](../docs/PERSISTENT_COMMENT_INGESTION.md), [frontend pages](../frontend/src/app/), [CI](../.github/workflows/ci.yml), [existing disclaimer](../docs/PHASE4_SETUP.md).

No claim of '100% finished', '1M proven' or 'public Facebook enabled' is supported as of this snapshot.
