# 30 — Knowledge Base Changelog and Source Revision Log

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
