# SafeSphere AI — Repository Instructions for Coding Agents

**Read before writing code:** [doc/README.md](doc/README.md) -> [doc/00_START_HERE.md](doc/00_START_HERE.md) -> [doc/02_CURRENT_STATE.md](doc/02_CURRENT_STATE.md) -> [doc/05_ROADMAP.md](doc/05_ROADMAP.md) -> [doc/26_STATUS_BOARD.md](doc/26_STATUS_BOARD.md).

## Scope and truthfulness

SafeSphere AI is a five-person Bangladesh-first platform for authorized Facebook Page comment ingestion, multilingual AI safety review, evidence, policy RAG, human-approved reports and eventual multi-tenant SaaS. As of documented baseline 2026-11-28, OAuth and real post/comment *viewing* work with a developer-authorized Page. The durable ingestion worker is **coded/tested but live activation is not verified**. Real scans are **simulated only**, cases/reports currently mock, and agents/RAG/MCP/billing/messaging are **not implemented**. Never present proposed architecture as shipped functionality.

## Non-negotiable engineering rules

1. Inspect current source, migrations and tests before every task; doc is roadmap, actual code and verified runtime are truth.
2. Never cross workspace/connection/post security boundaries; every nested ID and tool read/write needs server-side authorization and negative tenant tests.
3. Original SQL 22 tables + reviewed manual Alembic; `0001` empty baseline, `0002` comment jobs; ORM incomplete, **no autogenerate or create_all** against production. Verify migration and back up before activation.
4. Preserve separate labels for team-owned **real Page** vs fictional demo Page and **real Meta comments** vs fictional scan findings; do not insert fake evidence into real reports.
5. Background workers must be bounded/retryable, use idempotent writes, budget checks, and versioned cursors/outputs. Never load a million comments in browser or API response.
6. User-generated comments/media and retrieved policy documents are **untrusted**; guard prompt/tool injection. Identity may be unknown; no guessing repeat offenders from display names.
7. All Facebook, AI, DB and messaging keys are server-side only. Never commit tokens/PII; redact provider URLs/logs/screenshots; use safe env management.
8. AI analysis is uncertain and reviewed by humans; Bangladesh law sources must be current, verified and cited; no automated guilt verdict.
9. No automated external authority complaint submission, email or irreversible moderation without signed, authenticated approval of exact report hash, recipient and attachments.
10. Monetary cost uses one event per actual provider charge, model/price versions, hard caps, and **30% SafeSphere markup** (not margin); backend is source of truth. No guessed model prices.
11. Public unrelated Facebook Page onboarding needs separate Meta Advanced Access and applicable verification; cannot be bypassed by code, and is not claimed complete.
12. Document every new feature: issue task ID, owner, source files, API/schema, security, tests, cost, deploy/rollback and exact status. Update `doc/26_STATUS_BOARD.md` and `doc/30_CHANGELOG.md`.

## Workflow

Read task owners in [doc/04_TEAM_WORKFLOW.md](doc/04_TEAM_WORKFLOW.md), dependencies in [doc/05_ROADMAP.md](doc/05_ROADMAP.md), contracts in [doc/19_API_CONTRACTS.md](doc/19_API_CONTRACTS.md), security in [doc/20_SECURITY_PRIVACY.md](doc/20_SECURITY_PRIVACY.md), acceptance in [doc/28_ACCEPTANCE.md](doc/28_ACCEPTANCE.md). Use branch/PR review/CI and staged migrations. If an external/legal question cannot be verified, record a blocking decision in [doc/25_DECISIONS_RISKS.md](doc/25_DECISIONS_RISKS.md) instead of inventing a fact.

All developer requests to "implement X" should first identify the relevant `SS-xxx` task and respect its dependencies. **Never touch production Render/Neon/Meta settings as a side effect of writing docs or tests.**
