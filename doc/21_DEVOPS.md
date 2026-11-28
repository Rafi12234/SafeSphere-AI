# 21 — DevOps, Environments, Migration, Render/Vercel/Neon Deployment

**Observed stack/code:** Next.js on Vercel, FastAPI on Render, Neon PostgreSQL, GitHub Actions. **Not verified by this documentation PR:** live Neon schema revision, deployed ingestion worker, live flag value, Vercel/Render deploy SHAs. Treat these as **PENDING CONFIRMATION**.

## Environment separation

| Environment | Purpose | Requirements |
|---|---|---|
| Local | developer unit/UI tests | test accounts/fixtures only, local DB or disposable Neon branch, never production database for tests |
| CI | disposable PostgreSQL 16, isolated build tests | no production secrets, imported original SQL + manual migration to current head, pytests + frontend build |
| Staging | integration smoke, Meta role-authorized trial, QA/evals, worker | separate DB/keys and safe data, explicit flags, same code and migrations as production |
| Production trial | team-owned real Facebook Page | deploy verified + monitored + retention/security, keep feature flags controlled |
| Future public | unrelated authorized Page owners | separate approval/verification/privacy/operational signoff |

M1 owns infra lifecycle and secrets. Service settings follow `backend/app/config.py` plus new settings added via reviewed PRs.

## Variables that already exist

```env
DATABASE_URL=<secret; never commit>
JWT_SECRET=<secret; >=32 chars>
APP_ORIGIN=https://safe-sphere-ai-six.vercel.app
COOKIE_SECURE=true
SESSION_HOURS=8
FACEBOOK_APP_ID=<registered-app-id>
FACEBOOK_APP_SECRET=<secret>
FACEBOOK_CONFIG_ID=<login-configuration-id>
FACEBOOK_REDIRECT_URI=https://safe-sphere-ai-six.vercel.app/api/facebook/callback
FACEBOOK_GRAPH_VERSION=v27.0
FACEBOOK_TOKEN_ENCRYPTION_KEY=<secret Fernet key>
FACEBOOK_MOCK=false
COMMENT_INGESTION_ENABLED=false
```

These are **examples, not observed live Render environment values**. Use encrypted env groups or platform secret management; no actual credentials here. Keep `FACEBOOK_TOKEN_ENCRYPTION_KEY` stable across web+worker; rotating without decrypt/re-encrypt loses ability to read stored tokens.

## Safe persistent-ingestion activation (current highest priority)

**1. Back up Neon**, verify database URL selected and DB restore path; maintenance window/rollback plan. Inspect `alembic current` and confirm physical schema.

```bash
cd backend
python -m pip install -r requirements.txt
python -m alembic current
```

If already `0001_baseline`, run `python -m alembic upgrade head`. If no revision and the **entire original schema already exists**, independently verify then stamp `0001_baseline` once and upgrade. If already `0002_comment_ingestion`, do not rerun. If mismatch, STOP and reconcile; never drop/reimport production tables. See [existing runbook](../docs/PERSISTENT_COMMENT_INGESTION.md).

**2. Deploy Render Background Worker**, separate from HTTP service:
- root at repository: build `pip install -r backend/requirements.txt`; start `cd backend && python -m app.ingestion_worker`.
- root at `backend`: build `pip install -r requirements.txt`; start `python -m app.ingestion_worker`.
- Same read/write Neon and Meta secrets as appropriate, least-privilege credentials, resource/memory cap and restart policy.

**3. Enable flag** only after migration, privacy docs, worker healthy: set `COMMENT_INGESTION_ENABLED=true` on Render API+worker, deploy same Git SHA, verify flag and route.

**4. Smoke:** connect authorized own real Page, sync posts, select one, save comments, observe job `pending -> running -> completed`, count actual saved `is_demo=false` rows and verify no duplicates on rerun, compare authorized viewer and saved result, exercise fail/reatuh if feasible, check DB CPU and worker logs (redacted).

**5. Rollback:** switch flag off first to stop new queues/worker processing; preserve migrated schema/data; inspect jobs in retry/pending. Do not destructively downgrade a live database with stored comments without backup/migration plan.

## Vercel frontend and Render backend

Next.js `next.config.ts` rewrites browser `/api/*` to Render FastAPI. Keep `BACKEND_INTERNAL_URL` or matching runtime backend URL configured in **Vercel server** env (do not expose service API keys as NEXT_PUBLIC). Use correct `APP_ORIGIN` and HTTPS. Confirm frontend and backend deployed the same compatible API contract. Use health checks but also test DB, worker and Meta access separately.

## CI currently does

`.github/workflows/ci.yml`: Python 3.12, Postgres 16 with original imported SQL, stamp baseline and upgrade migration, `python -m compileall -q app`, pytest, Node 22 `npm ci` and Next production build. Passing CI is **not** proof of production deployment; record run URL and deployment commit.

Add staged integration CI, typed OpenAPI drift tests, security scans, tests on rollback/restart, E2E tests, metrics on worker. Do not give PR workflows production DB or model keys.

## New services planned

- Independent AI worker process consuming `ai_jobs`, with access to approved OpenAI models/provider keys, price catalog and budget guard.
- Media processing and PDF/report worker with private object storage, malware scanner, rendering container limits.
- Telegram adapter / optional WhatsApp adapter with official signed webhooks and separate secrets.
- RAG ingestion worker and index rebuild job for approved policy sources; keep source hashes.
- Monitoring/alerts and optional object storage, queue broker **only when needed**.

Every service needs minimal IAM/env access, resource limits, retry/health, logs redaction, cost attribution and backup/restore.

## Deployment checklist

- [ ] Release commit SHA, change list, PRs, CI green, migration ahead/behind known.
- [ ] Staging deployed first, secrets current, feature flags default safe.
- [ ] DB backup and restore tested; migrations manual review and lock effects.
- [ ] Web/worker version compatible; no secrets exposed in frontend/logs.
- [ ] Smoke new API + old API + actual authorized Page.
- [ ] Tenant security, cost ceilings and approval/send gating tests.
- [ ] Alerts/dashboards configured for errors, queue age, DB pressure and AI spend.
- [ ] Rollback decision maker M1 and runbook link on hand.

## No silent public activation

Enabling public web hosting **does not** grant public Meta scopes. A student team can operate its authorized demo Page without telling users their unrelated Pages will connect. Only after independent Meta App Review/Advanced Access and business requirements where applicable may public onboarding be advertised.
