# 30 — Knowledge Base Changelog and Source Revision Log

## 2026-11-29 — SS-001 Neon baseline stamp & `0002_comment_ingestion` migration verified

- **Task IDs and owners:** `SS-001` (`M1` / owner-confirmed)
- **PR and commit SHA:** Local workspace on `main` at commit `2f1d77698060a02e6e291b5388c82a86826b3602` (`2f1d776`)
- **Docs and contracts changed:** [26_STATUS_BOARD.md](26_STATUS_BOARD.md), [30_CHANGELOG.md](30_CHANGELOG.md)
- **Code and schema changed:** No code changes. On Neon (`neondb`, host `ep-little-brook-bd27159h.c-8.us-east-2.aws.neon.tech`), after confirming a child backup branch, stamped unstamped 22-table database at `0001_baseline` and ran `alembic upgrade head` to `0002_comment_ingestion`.
- **CI/staging and actual production status:** Verified on target Neon `neondb`: `alembic_version = 0002_comment_ingestion`, 24 tables present (`comment_ingestion_jobs` with 18 columns), `social_comments.author_display_name` present, and indexes `comment_ingestion_jobs_pkey`, `ix_comment_ingestion_claim`, `ix_comment_ingestion_workspace`, `ix_social_comments_real_post_keyset`, `uq_comment_ingestion_active_post` present. Render background worker (`SS-002`) and `COMMENT_INGESTION_ENABLED=true` (`SS-003`) remain **not yet active**.
- **Security/data/billing effect:** Additive schema only; existing 22 tables and rows preserved; `COMMENT_INGESTION_ENABLED` remains `false`.
- **Rollout/rollback:** Keep `COMMENT_INGESTION_ENABLED=false` until `SS-002`/`SS-003`; child backup branch exists in Neon for restore if needed.
- **Known open decisions:** Unchanged (`SS-002` worker deploy, `SS-003` privacy/flag review, `ADR-009`..`ADR-022`).

## 2026-11-28 — Initial master `doc/` knowledge base

**Basis:** GitHub `main` commit `9e3fed1d36e1dc3409bb26c00d9cdb6dbda30b33` inspected; legacy `docs/` setup/specs, 22-table original SQL, Alembic `0002`, current routers/workers, Next.js pages/queries and GitHub Actions reviewed. The latest documentation PR introduces **planning references only**, not working AI features or live infrastructure changes.

Created the documentation set:
- Entry: `README.md`, `00_START_HERE.md`, `01_PRODUCT_VISION.md`, `02_CURRENT_STATE.md`.
- Governance: `03_ARCHITECTURE.md`, `04_TEAM_WORKFLOW.md`, `05_ROADMAP.md`, `06_GITHUB_COLLABORATION.md`, `25_DECISIONS_RISKS.md`, `26_STATUS_BOARD.md`.
- Data: `07_DATABASE_SCHEMA.md`, `08_DATA_LIFECYCLE.md`, `09_FACEBOOK_INGESTION.md`, `10_SCALABILITY.md`.
- AI: `11_AI_TEXT_ORCHESTRATION.md`, `12_VISUAL_INCIDENTS.md`, `13_POLICY_RAG.md`, `14_MCP_SERVERS.md`, `27_AI_EVALUATION.md`.
- Domain flows: `15_EVIDENCE_REPORTS.md`, `16_MESSAGING.md`, `17_COSTS_BILLING.md`.
- Product contracts/quality: `18_FRONTEND_PAGES.md`, `19_API_CONTRACTS.md`, `20_SECURITY_PRIVACY.md`, `21_DEVOPS.md`, `22_TEST_PLAN.md`, `23_META_PUBLIC_LAUNCH.md`, `24_INCIDENT_RESPONSE.md`, `28_ACCEPTANCE.md`, `29_OPERATIONS.md`.

**Not changed:** service code, existing database, Render/Vercel/Neon runtime configuration, actual Meta access level, real AI functionality, external email submission.

## Updating this log

On each meaningful change add:

```md
## YYYY-MM-DD — Feature/document change
Task IDs and owners:
PR and commit SHA:
Docs and contracts changed:
Code and schema changed:
CI/staging and actual production status:
Security/data/billing effect:
Rollout/rollback:
Known open decisions:
```

Do not record a future target as completed. Distinguish docs-only merge, code implementation, live deployment, Meta external approval and 1M performance verification. The [status board](26_STATUS_BOARD.md) is the operational indicator, not this historical log.
