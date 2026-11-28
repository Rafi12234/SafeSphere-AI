# SafeSphere AI — Engineering Knowledge Base

**Status baseline:** 2026-11-28 · **Source:** GitHub `main` commit `9e3fed1d36e1dc3409bb26c00d9cdb6dbda30b33` · **Maintainers:** five-person SafeSphere AI team.

This is the **entry point for humans and coding agents**. The `doc/` directory is a **plan and verified code audit**, not proof that planned features are deployed. Confirm live state separately. For implementation truth, inspect source code, migrations, tests and deployment evidence. See [agent instructions](00_START_HERE.md) before changing code.

## Classification — never mix these up

- **WORKING/OBSERVED:** Confirmed by application behavior or a successfully exercised workflow; scope is explicitly stated.
- **CODED/CI-VERIFIED:** Present on `main` and passed automated checks, but live activation is unconfirmed.
- **PENDING ACTIVATION:** Requires infrastructure, migration, credentials, or a production smoke test.
- **PLANNED:** Proposed design; **not implemented**. Never make product or legal claims based on it.
- **EXTERNAL BLOCKER:** Requires Meta/WhatsApp/authority approval or third-party readiness; code does not override it.
- **DECISION REQUIRED:** Team must resolve options before implementation, with an ADR in [decisions](25_DECISIONS_RISKS.md).

## Read in this order

1. [00 — New member / AI agent onboarding](00_START_HERE.md)
2. [01 — Product vision and honest boundaries](01_PRODUCT_VISION.md)
3. [02 — Current code audit and gaps](02_CURRENT_STATE.md)
4. [03 — Reference architecture and data flows](03_ARCHITECTURE.md)
5. [04 — Five members, responsibilities and coordination](04_TEAM_WORKFLOW.md)
6. [05 — Ordered roadmap and acceptance criteria](05_ROADMAP.md)
7. [26 — Living status board](26_STATUS_BOARD.md)

## Technical reference

| Area | Documentation |
|---|---|
| Git & contracts | [06 Collaboration and PRs](06_GITHUB_COLLABORATION.md), [19 API contracts](19_API_CONTRACTS.md) |
| Database | [07 Existing SQL schema](07_DATABASE_SCHEMA.md), [08 Storage, migrations and lifecycle](08_DATA_LIFECYCLE.md) |
| Meta & ingestion | [09 OAuth and comment ingestion](09_FACEBOOK_INGESTION.md), [23 Permissions and public release](23_META_PUBLIC_LAUNCH.md) |
| Scale | [10 One-million-comment performance design](10_SCALABILITY.md), [29 Operations & monitoring](29_OPERATIONS.md) |
| Models | [11 Text AI and orchestration](11_AI_TEXT_ORCHESTRATION.md), [12 Visual and incidents](12_VISUAL_INCIDENTS.md), [27 Prompts and evaluation](27_AI_EVALUATION.md) |
| RAG | [13 Bangladesh policy RAG](13_POLICY_RAG.md) |
| MCP | [14 MCP servers and tool contracts](14_MCP_SERVERS.md) |
| Reports | [15 Evidence, reports, approvals and sending](15_EVIDENCE_REPORTS.md) |
| Messaging | [16 Telegram and WhatsApp](16_MESSAGING.md) |
| Money | [17 Usage ledger, AI cost + 30% markup](17_COSTS_BILLING.md) |
| UI | [18 Every frontend page](18_FRONTEND_PAGES.md) |
| Quality & security | [20 Security/privacy](20_SECURITY_PRIVACY.md), [22 Testing/load/evals](22_TEST_PLAN.md), [28 Definition of done](28_ACCEPTANCE.md) |
| Deployment | [21 Deployment/runbook](21_DEVOPS.md), [24 Incident response](24_INCIDENT_RESPONSE.md) |
| Governance | [25 Decisions/risks/questions](25_DECISIONS_RISKS.md), [30 Changelog](30_CHANGELOG.md) |

## Source-of-truth hierarchy

1. Observed production behavior and verified deployment/migration version.
2. Current `main` source code, manually reviewed SQL/Alembic, tests and CI results.
3. `doc/02_CURRENT_STATE.md` with dated evidence and `doc/26_STATUS_BOARD.md`.
4. Existing `docs/PHASE*.md`, `docs/PERSISTENT_COMMENT_INGESTION.md` and `docs/specs/` (some describe **past demo scope**, not target architecture).
5. Proposed architecture in this folder.

When statements conflict, **do not silently update to the nicer story**. Update documentation and open a blocking issue. No secrets, real victim data, tokens, private chats or third-party PII in commits, issues, prompts, tests or screenshots.

## Change procedure

Every feature PR: update the appropriate reference doc, task row in [status board](26_STATUS_BOARD.md), new/changed API and DB contract, tests, operator notes, and [changelog](30_CHANGELOG.md). Use `[CODED]` until independently deployed/tested. A staging smoke-test result never implies public approval.

Useful existing materials: [repository README](../README.md), [authoritative initial SQL](../database/SafeSphere_AI_Database_Schema_v1.sql), [current migrations](../backend/alembic/versions/), [existing ingestion runbook](../docs/PERSISTENT_COMMENT_INGESTION.md), [Meta onboarding constraints](../docs/FACEBOOK_PUBLIC_ONBOARDING.md).
