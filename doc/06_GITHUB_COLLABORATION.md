# 06 — GitHub Workflow, Branches, API Handoffs and Review Gates

## Repository rules (proposed policy)

- `main` is always deployable; branch protection should require CI, at least one independent review, and no unresolved security checks.
- Never commit `.env`, Facebook tokens, Neon database connection strings, OpenAI API keys, verification documents, actual Facebook comments or personal evidence.
- One issue = one independently testable vertical feature. Branch convention: `feat/ss-014-a1-taxonomy`, `fix/ss-006-meta-limits`, `docs/ss-xxx-handover`.
- Keep PRs small; split migration, safe backfill, new API, frontend switch, removal into gated changes where needed.
- Do **not** force-push shared branches without communicating; resolve conflicts with actual source, not assumptions.

## Pull request template (copy into PR)

```md
### Task
SS-xxx — Title
Owner: Mx / handle
Dependencies/related PRs:

### Truthful before/after
Before:
Implemented now:
Explicitly NOT included:

### Contract and schema
API inputs/outputs/status/error/auth/pagination:
DB migration/index/backfill; existing-data compatibility:
Feature flags / environment additions:
Permissions and external provider dependencies:

### Security/data handling
Workspace/RBAC/CSRF checks:
PII/token treatment and retention:
Model/RAG/prompt-injection and approval risks (if relevant):
Usage metering and deduplication:

### Tests
Unit:
Postgres integration:
Frontend type/build and E2E:
Adversarial/security/tenant-isolation:
Synthetic/load tests:
Local/staging screenshots (redact private data):

### Deployment
Migration order:
Rollout flag:
Health/smoke test:
Monitoring:
Rollback:
Docs/board/changelog updated:
```

## CI present vs required additions

**Present** `.github/workflows/ci.yml`: PostgreSQL 16 service, initial imported schema, stamp `0001` and migrate to head, Python compile/pytest, Next.js build.

**To add in phases:** frontend ESLint and typechecks explicitly, OpenAPI -> TypeScript schema drift test, lint/format and mypy/pyright, dependency/SBOM/secret scanning, migration upgrade + downgrade on disposable DB, unit/integration E2E, coverage thresholds, fuzz/adversarial tests, seeded synthetic load pipeline, container scanning, preview deployment and staging smoke.

Never run destructive downgrade or database import in production CI. Protect main deploy credentials from PRs.

## API contract-first integration

1. Producer publishes endpoint spec or OpenAPI/Pydantic schema with auth requirements and examples.
2. Consumer confirms response shape/pagination/zero/partial/error semantics.
3. Use fixtures with clear synthetic IDs; preserve snake_case API and camelCase view-model mapping.
4. CI checks contract compatibility. Breaks require versioned migration / coordinated UI upgrade.
5. Producer hands over a test endpoint and reproducible smoke; frontend DRIs can integrate independently.

For each endpoint specify: method/path, caller role, tenant scope, request schema, response schema, error HTTP status, idempotency key, pagination cursor, audit event, rate limit and cost effects.

## DB migration protocol

- Original 22-table schema in `database/SafeSphere_AI_Database_Schema_v1.sql` is authoritative baseline, `0001_baseline` is an empty stamp, `0002_comment_ingestion` is first real delta.
- New changes use reviewed manual Alembic migrations, **not autogenerate** because ORM mapping is incomplete.
- Backup/staging test first; separately validate exact live `alembic_version`, lock/index creation impacts and rollback.
- Expand -> backfill async in batches -> migrate API -> contract; clean-up in a later release.
- Never use `create_all()` on Neon production.

## Team coordination routine

Daily async updates from [04](04_TEAM_WORKFLOW.md). Two weekly integration reviews; one weekly real-data demo; M1 checks secrets, migrations, external send. Update [26](26_STATUS_BOARD.md) when PR merges **and again** on production verification.

**Handoff definition:** source code, tests, exact commit, API docs, migration, runbook, reproducible smoke, unresolved risks, cost/security notes. "I finished the frontend" is not a handoff.

## Release gates

- Merge: all CI green + required reviews.
- Deploy: migrations applied, secrets configured, monitoring ready, rollback possible.
- Verify: real request/migration/worker behavior confirmed on target environment, event IDs redacted.
- Public: third-party approval, privacy/ToS/compliance and cross-tenant security signoff; separate from internal demonstration.

## Governance and communication artifacts

- GitHub Issues: detailed task records; GitHub Projects: assignee/status/priority/current sprint.
- `doc/26_STATUS_BOARD.md`: curated release + dependency truth (updated in PR).
- `doc/25_DECISIONS_RISKS.md`: unanswered legal, Meta, money and architecture decisions.
- `doc/30_CHANGELOG.md`: what docs/code changed and why, not a claim of deploy.
