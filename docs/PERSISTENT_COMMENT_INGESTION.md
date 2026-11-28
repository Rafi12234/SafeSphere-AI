# Persistent comment ingestion: deploy and operate safely

This phase extends SafeSphere AI's working **read-only** Facebook comment
viewer with a durable, workspace-scoped PostgreSQL ingestion queue. It does
**not** implement real AI classification; `/scans` still uses clearly labeled
fictional fixtures.

## Architecture and 1M-comment constraints

```text
Next.js POST /api/ingestion/jobs (selected post UUIDs; returns 202)
            |
FastAPI validates workspace + selected authorized Page; queues per-post jobs
            |
Neon comment_ingestion_jobs (Postgres durable queue, leases, retry/checkpoints)
            |
Render background worker(s): at most one Meta Graph comments page per job claim
            |
Page token decrypted in backend only -> Meta Graph API (100/page, cursor)
            |
One transaction: upsert authors/comments + save cursor + update job progress
            |
GET /api/ingestion/jobs and /api/ingestion/posts/{uuid}/comments
            |
Neon indexes + UUID keyset pagination -> Next.js saved-comment viewer
            |
Future separate AI classification workers -> scans/findings/incidents/reports
```

- A million comments would require **at least 10,000 Meta requests** at 100
  records per page. Rate limits, access scope, expiration, comment visibility,
  and Meta deep-pagination constraints can prevent complete retrieval. Never
  promise every comment will be available.
- Work is bounded: one Graph page (up to 100) per database transaction.
- Queue leases with SKIP LOCKED allow multiple workers to claim **different**
  jobs safely. If a worker crashes, an expired lease is reclaimable. A page
  may be refetched, but the provider comment ID and SQL unique index prevent
  duplicate stored rows.
- All job and comment reads are scoped to the authenticated workspace; each
  post and connection is validated together. No raw Meta token reaches the
  browser.
- Available author IDs are stored separately for permitted, stable identities;
  missing IDs are never guessed from names. Demo records remain separate.
- A per-worker delay and retry/backoff are implemented. A **distributed,
  per-Page throttler based on Meta's usage headers is still needed before
  scaling to many workers/Pages**. Increase concurrency cautiously.
- The first indexed saved-comment read uses UUID keyset order for stable,
  bounded pages of up to 100, **not chronological order** and not OFFSET.
- Deletion/edits after a previous sync, incremental change tracking/webhooks,
  data retention automation, metrics/alerts, and the actual AI workers are
  further engineering phases. This is the durable *foundation*, not proof
  of a tested 1-million-comment production load.

## Step 1 — Back up Neon and apply migration

The existing original SQL schema was imported manually and Alembic
`0001_baseline` is intentionally empty. Do **not** re-import the original SQL
over an existing database. Do not run Alembic autogenerate.

Use the **same database URL** as the Render backend, locally through a safe
environment or Render Shell (do not paste credentials into chat):

```bash
cd backend
python -m pip install -r requirements.txt
python -m alembic current
```

If `alembic current` returns **0001_baseline**, run:

```bash
python -m alembic upgrade head
```

If it returns **nothing**, and you independently confirmed all original
tables already exist but Alembic was never stamped, run **once**:

```bash
python -m alembic stamp 0001_baseline
python -m alembic upgrade head
```

If it already returns **0002_comment_ingestion**, skip migration. Stop and
investigate if the actual schema and migration history disagree. The migration
adds `comment_ingestion_jobs`, a keyset index and an optional comment-author
display-name field, without dropping old comments or demo scans.

```bash
python -m alembic current
# Expected: 0002_comment_ingestion
```

## Step 2 — Create a Render background worker

Use the **same GitHub repository and branch as the web API**. It is a separate
Render **Background Worker** (not a second HTTP web service).

If Render service root directory is repository root:

- Build command: `pip install -r backend/requirements.txt`
- Start command: `cd backend && python -m app.ingestion_worker`

If its root directory is `backend`:

- Build command: `pip install -r requirements.txt`
- Start command: `python -m app.ingestion_worker`

Configure the worker with **the same secure database and Facebook settings**
used on Render web backend, including `DATABASE_URL`, `JWT_SECRET`,
`FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`, `FACEBOOK_CONFIG_ID`,
`FACEBOOK_GRAPH_VERSION`, `FACEBOOK_REDIRECT_URI`,
`FACEBOOK_TOKEN_ENCRYPTION_KEY` and `APP_ORIGIN`.

Set `COMMENT_INGESTION_ENABLED=true` **on both** Render web backend and the
new worker **after** completing the migration and reviewing the updated
privacy/deletion pages. Never commit these secrets.

Initially run **one worker instance**; monitor Meta API limits, worker uptime,
Neon connection counts, PostgreSQL indexes, storage and cost before expanding.

## Step 3 — Use and validate

1. In the live SafeSphere website, connect your authorized Facebook Page.
2. Sync posts, select one post with real comments.
3. In **Persistent comment ingestion**, click **Save selected comments**.
4. The API replies immediately with a job; the separate worker fetches,
   checkpoints and stores each page.
5. Wait for `completed` status (or review `retry` / `failed`); use
   **View saved comments** for indexed database results.
6. Repeat on the same post to verify no duplicate provider comment IDs.
7. Use multiple Posts to verify that separate jobs can be queued.
8. Existing **Real Facebook comments** remains a live, read-only viewer.
   **Start scan** still creates an explicitly fictional demo scan, not live AI.

## API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/ingestion/jobs` | Body `{"post_ids":["uuid"]}`, up to 25, 202 response |
| GET | `/ingestion/jobs` | Latest 50–100 jobs, scoped to workspace |
| GET | `/ingestion/jobs/{job_uuid}` | Status, fetched count and retry/errors |
| GET | `/ingestion/posts/{post_uuid}/comments?limit=50&after_id=uuid` | UUID keyset saved comments |

These are exposed through frontend `/api/` rewrites. When
`COMMENT_INGESTION_ENABLED=false`, persistent ingestion is inert, while
ordinary live comment viewing continues to work.

## Future public-release checklist

- Obtain Meta authorization/Advanced Access for unrelated Page owners.
- Add per-Page shared rate governance and monitoring/alerting.
- Add incremental sync/webhooks, deletion/edited-comment reconciliation,
  efficient time-sorted search, retention/erasure workflows, request rate
  limits and audit/security hardening.
- Add separate AI job queue with batching, calibrated safety classification,
  cost controls and human review; route findings into evidence/report workflow.
- Run load testing with synthetic data at 500k and 1M rows and measure query
  plans, ingest throughput, connection pooling, backup/restore and spend.
- Ensure consent, privacy policy, access controls and Meta policy compliance
  before any public launch.
