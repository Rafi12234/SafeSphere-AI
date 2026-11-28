# 04 — Five-Member Ownership, Communication and Handoffs

**Names are intentionally unspecified.** Fill in real names/handles in the roster through a PR; do not claim an individual has accepted responsibility until they do. One **DRI** (directly responsible individual) per task.

## Roster — replace placeholders together

| Role | Placeholder | Accountability | Primary code areas |
|---|---|---|---|
| **M1** Platform Lead / Integrator | **ASSIGN_NAME_M1** | Architecture, permissions/Meta review, deployment, DB migrations, auth/security, budgets, integrations, outbound send controls | `backend/app/config.py`, `auth.py`, Alembic, Render/Neon, CI |
| **M2** Social Connectors Engineer | **ASSIGN_NAME_M2** | Meta page/post/comment ingestion, paging, author/media capture, rate governance, social MCP, messaging transports | `facebook*.py`, `posts*.py`, `comments.py`, `ingestion*.py` |
| **M3** AI/ML Engineer | **ASSIGN_NAME_M3** | A1/A2/A3, evaluation datasets, structured outputs, model routing and AI processing workers | future `agents/`, `workers/`, `ai_model_runs` |
| **M4** Evidence/RAG/Reporting Engineer | **ASSIGN_NAME_M4** | Bangladesh RAG, evidence cases, A4/A5, policy MCP, PDF/versioning, approval contracts | future `rag/`, `cases/`, `reports/`, `mcp/` |
| **M5** Frontend/QA Engineer | **ASSIGN_NAME_M5** | Every interactive screen, API integration, auth UX, cases/scans/reports/review/billing UI, E2E/accessibility | `frontend/src/` |

M1 is final integration owner, **not** a bottleneck for each UI change; cross-area changes need affected DRIs' approval.

## Working agreement

**GitHub is the source of truth.** Conversation/chat conveys notices, not permanent specifications. Every work item is a GitHub issue with an ID in [roadmap](05_ROADMAP.md), one DRI, dependency list, acceptance criteria, links to PR and test evidence. A PR cannot silently claim a task finished. Link the exact SHA and environment.

**Daily async standup** (in one pinned team chat thread or GitHub Discussion):

```text
Date (Asia/Dhaka): YYYY-MM-DD
Member: Mx / handle
Yesterday: SS-xxx (PR/commit; DONE or BLOCKED)
Today: SS-yyy (concrete deliverable)
Blocker: owner + action needed + impact
API/DB/permissions changed?: yes/no
New tests or smoke evidence:
```

**Twice-weekly integration:** M1 checks dependency conflicts, high-risk migrations, secrets and deploy blockers; M5 reviews UI contracts; M2–M4 agree event payloads before building dependent features. **Weekly demo:** working product behavior only, one Page, genuine comments, actual API cost (or clearly estimated) and blockers shown.

## Status states

`TODO -> READY -> IN_PROGRESS -> IN_REVIEW -> CODED -> DEPLOYED -> VERIFIED`.

Use `BLOCKED` with blocker link/owner and proposed unblocking action; use `DEFERRED` for explicitly out-of-scope work. **CODED != DEPLOYED != VERIFIED**. Do not use `DONE` until acceptance and release gates pass.

## Dependency handoffs

| Producer | Consumer | Deliverable before handoff |
|---|---|---|
| M1 database/contracts | M2/M3/M4/M5 | reviewed Alembic migration, OpenAPI schema, fixtures, rollback plan |
| M2 ingestion | M3 safety | saved comment IDs, content versions, ingestion events, data quality flags, authorization checks |
| M3 safety | M4 cases | persisted `scan_findings` with labels/severity, model/prompt versions, uncertainty, source provenance |
| M4 cases/reporting | M5 UI | stable paginated case/report endpoints, screenshots/test fixtures, RBAC and state machine |
| M4 approval | M1 outbound | version/recipient/attachments exact hash, strong-approval event and delivery contract |
| M1 billing | M5 UI | reconciled ledger definitions, summaries and invoice status; never compute money authoritatively in client |

## Merge responsibility

DRI authors PR; one peer reviews normal PR; high-risk auth/migrations/money/outbound changes need M1 + domain reviewer; author cannot solely approve dangerous path. M1 performs deployment/rollout check, M5 validates user journeys, DRI adds evidence to status board.

## Disagreements

Open a short ADR: context, options, decision, rationale, consequences, security/cost, date, owner; M1 decides cross-platform architecture, but recorded objections and unknowns remain visible. Never resolve using a hallucinated Meta permission or unverified Bangladesh official address.

## Escalation

- **Immediate stop/notify M1:** credential leak, cross-tenant access, unapproved email/report delivery, invented evidence, database migration drift, large runaway costs.
- **Within next integration:** Meta permission change, data retention/legal question, latency regression, worker retry storm, repeated model false positives.
- **Open backlog item:** visual polish, internal refactor, optional chart, non-critical enhancement.

## Protect team velocity

Maximum one high-risk migration per release; separate AI and ingestion workers; mock contracts in CI; avoid simultaneous edits to `backend/app/models.py`, migration, `frontend/src/lib/api/adapters.ts` without owner coordination. Use small vertical PRs (schema/API/test/UI). Every PR must state what it does **not** implement.
