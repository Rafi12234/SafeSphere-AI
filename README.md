# SafeSphere AI — Hackathon Demo (Phases 1–4)

**Official repo:** https://github.com/Rafi12234/SafeSphere-AI

> **Team planning & AI-agent onboarding:** [Complete SafeSphere engineering handbook (doc/)](doc/README.md) · [Start here](doc/00_START_HERE.md) · [Five-member task ownership](doc/04_TEAM_WORKFLOW.md) · [41-task roadmap](doc/05_ROADMAP.md) · [Live status board](doc/26_STATUS_BOARD.md). This documentation distinguishes implemented demo functionality from planned production features.

SafeSphere AI is a **Next.js 16 / FastAPI / PostgreSQL** hackathon prototype. It connects authorized Facebook Pages, lists their published posts, displays live comments for selected posts through the authorized Page token, and demonstrates explicitly fictional harassment-scanning results. The repository includes the original `SafeSphere_AI_Database_Schema_v1.sql` schema for clean database installations.

## Implemented

- **Phase 1:** registration, login/logout, JWT HttpOnly cookie session, user + workspace + owner membership, protected Next.js dashboard, FastAPI health endpoints.
- **Phase 2:** server-side Facebook Login for Business authorization (configured via `config_id`), one-time hashed OAuth state, authorization code exchange, `/me/accounts` Page discovery, encrypted Page-token storage, Page selection, disconnect, and frontend connection status.
- **CI:** `.github/workflows/ci.yml` runs backend unit tests and a PostgreSQL-backed integration test against a disposable PostgreSQL service, plus a Next.js production build.
- **Phase 2 test fallback:** optional `FACEBOOK_MOCK=true` exposes **Try Demo Connection**. This creates a **fictional** Page record (`is_demo=true`) with **no Facebook token**; the UI clearly labels it **Demo Data**.
- **Phase 3:** read-only authorized published Facebook Page post retrieval via Graph API, secure backend token decryption, PostgreSQL post caching, cursor-based older-post sync, pagination, and a multi-select posts dashboard. The posts can now be selected for the fictional demo scan in Phase 4.
- **Read-only comment viewer:** On the Posts page, select real Page posts, then use **View comments** or **Fetch comments for all selected posts** to retrieve actual Facebook comments and replies via the Graph API. Results are fetched page-by-page and shown in the browser; they are not saved to PostgreSQL or fed into the simulated scan. Meta may require `pages_read_user_content` on the Page token, and hidden/restricted/deleted content may not be available. For that scope, update Facebook Login for Business's permission configuration and reconnect the Page. This works only for Pages your app/token is authorized to read, subject to Meta access rules.
- **Optional persistent comment ingestion:** When `COMMENT_INGESTION_ENABLED=true` and migration `0002_comment_ingestion` is applied, selected post comments can be queued for durable background retrieval using a separate Render worker, cursor checkpoints, bounded bulk upserts, safe retries, and indexed stored-comment pagination. The live viewer is unchanged. See [deployment/limits](docs/PERSISTENT_COMMENT_INGESTION.md).
- **Phase 4:** selected post IDs persist with each 18-second clock-driven **simulated** scan. Prewritten fictional Bangla/Banglish/English comments, author aliases, severity labels, analytics, repeat-account indicators, demo incidents and history are stored and shown with prominent **Demo Data** warnings. The simulated scan does not use the live comment viewer, and no AI inference is run.
- **Future Phase 5:** deployment and end-to-end acceptance testing.

**Not implemented:** Instagram, live AI models, media analysis, evidence generation, WhatsApp/Telegram, billing, cybercrime complaint submission, Meta App Review, and any moderation/write actions.

## Setup instructions

For persistent ingestion, first read **[docs/PERSISTENT_COMMENT_INGESTION.md](docs/PERSISTENT_COMMENT_INGESTION.md)**.

Read **[docs/PHASE2_SETUP.md](docs/PHASE2_SETUP.md)** for Facebook connection setup, then **[docs/PHASE3_SETUP.md](docs/PHASE3_SETUP.md)** for real post retrieval, and **[docs/PHASE4_SETUP.md](docs/PHASE4_SETUP.md)** for simulated scanning, exact local commands, PostgreSQL verification and demo caveats.

For customer onboarding and Facebook's **App not active** / App Review restrictions, see **[docs/FACEBOOK_PUBLIC_ONBOARDING.md](docs/FACEBOOK_PUBLIC_ONBOARDING.md)**. Customers connect managed Facebook **Pages**, never personal profiles; public Facebook OAuth requires Meta activation and the relevant advanced permissions.

### Public legal-information pages (Meta publishing prerequisites)

The public legal pages live in [`docs/index.md`](docs/index.md), [`docs/privacy-policy.md`](docs/privacy-policy.md), [`docs/terms-of-service.md`](docs/terms-of-service.md), and [`docs/data-deletion.md`](docs/data-deletion.md). The [Jekyll configuration](docs/_config.yml) is ready to deploy via GitHub Pages. **GitHub Pages is not automatically enabled by these commits.** The repository owner must set **Settings → Pages → Deploy from a branch → main /docs**, save, and verify the HTTPS pages load before entering the URLs into Meta App Settings → Basic. Read [publication instructions](docs/FACEBOOK_PUBLIC_ONBOARDING.md#publish-the-legal-information-site-before-app-review).

The existing deletion method is an email-based request, not an implemented automatic account deletion button; the team must actually process verified requests. The contact email in the legal pages must be monitored and confirmed by the app owner.

## Important database notes

- The existing PostgreSQL schema is authoritative. The source SQL is included at `database/SafeSphere_AI_Database_Schema_v1.sql` for future reproducibility.
- If you already created the database in pgAdmin, **do not rerun the SQL**.
- Phases 2–4 reuse the original schema. **Persistent comment ingestion requires manual Alembic revision `0002_comment_ingestion`**, then a separate Render background worker. Do not activate it before migration. See [runbook](docs/PERSISTENT_COMMENT_INGESTION.md).
- The current Alembic `0001_baseline` is intentionally empty because the initial schema was imported with pgAdmin. Before deployment to a fresh server, apply the full SQL once and then `alembic stamp head`.
- **Do not run Alembic `--autogenerate`** until all 22 existing tables are mapped; otherwise it may propose dropping unmapped tables.

## Security

- Never commit `.env`, `.env.local`, OAuth codes, Graph API access tokens, JWT secrets, PostgreSQL passwords, or Fernet keys.
- Production: use HTTPS, `COOKIE_SECURE=true`, correct `APP_ORIGIN`, exact Meta redirect URI, and controlled Meta app access. Restrict runtime log configuration so callback query codes and token-bearing Graph URLs never appear in access/request logs.
- We use backend-only Meta Graph API calls; access tokens are Fernet-encrypted **before** writing to the database and **never** returned by application endpoints.
- Existing authentication remains intentionally minimal for hackathon use. Complete rate limiting, CSRF hardening, email verification, password recovery, security review, CI, monitoring, deauthorization/data-deletion policies, and Meta App Review remain needed for a publicly available product.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | API health |
| GET | `/health/db` | PostgreSQL check |
| POST | `/auth/register` | Register and create workspace |
| POST | `/auth/login` | Log in |
| POST | `/auth/logout` | Log out |
| GET | `/auth/me` | Current user/workspace |
| GET | `/facebook/connect` | Redirect to Meta authorization |
| GET | `/facebook/callback` | Verify state, exchange code, save authorized Pages |
| GET | `/facebook/connection` | List Page connections (never returns tokens) |
| POST | `/facebook/select-page` | Choose a Page for Phase 3 |
| DELETE | `/facebook/connection?connection_id=UUID` | Clear a Page's locally stored token |
| POST | `/facebook/demo-connect` | Optional fictional Page (only with `FACEBOOK_MOCK=true`) |
| GET | `/posts/{post_uuid}/comments?after=CURSOR` | Fetch one page (up to 100) of live comments and replies for a selected Page-owned post; repeat with the returned cursor |\n| POST | `/ingestion/jobs` | Queue background retrieval of up to 25 selected posts (requires worker/migration/flag) |\n| GET | `/ingestion/jobs` | Poll workspace-scoped ingestion progress |\n| GET | `/ingestion/posts/{post_uuid}/comments` | Indexed keyset pagination of persisted real comments |
| GET | `/posts?limit=24&offset=0` | List cached posts for the selected Page/workspace |
| POST | `/posts/sync` with `{"mode":"latest"}` | Read newest Page-owned published posts from Meta and cache them |
| POST | `/posts/sync` with `{"mode":"older"}` | Fetch an older batch using the server's stored Graph cursor |
| POST | `/scans` with `{"post_ids":["uuid", "uuid"]}` | Create a fictional timed scan for selected cached posts |
| GET | `/scans` | View recent simulated scans in the active workspace |
| GET | `/scans/{scan_id}` | View time-based progress and, after completion, fictional findings and analytics |

The frontend calls these through `/api/*` using `frontend/next.config.ts` rewrites.
