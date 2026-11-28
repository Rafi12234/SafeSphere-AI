# 00 — Start Here: New Member and AI Coding Agent Protocol

**Objective:** An engineer or coding agent must be productive within one reading session **without assuming anything is already built**.

## 15-minute onboarding

1. Read [product scope](01_PRODUCT_VISION.md), [current verified state](02_CURRENT_STATE.md), [architecture](03_ARCHITECTURE.md) and [task board](26_STATUS_BOARD.md).
2. Identify your assigned **Member M1–M5**, task ID, dependencies and acceptance test in [roadmap](05_ROADMAP.md).
3. Inspect **actual files** before coding: `backend/app/main.py`, relevant routers, `backend/app/models.py`, `database/SafeSphere_AI_Database_Schema_v1.sql`, migration history; `frontend/src/lib/api/` and route component.
4. Reconcile planned API/DB changes with [API contracts](19_API_CONTRACTS.md) and [schema](07_DATABASE_SCHEMA.md). Draft changes if new contracts are required.
5. Confirm environment: local or staging, **never assume production secrets are available**.
6. Create a branch and issue for your task; update status only after tested PR + deployment evidence.

## Rules every coding agent MUST obey

- **Never invent feature completion.** Current `/scans` are fictional; `/cases` and `/reports` currently use mock/local data. Do not relabel them as real.
- **Never cross tenants:** every SQL read/write must authorize `workspace_id`; verify `connection_id` and `post_id` together, not user-supplied IDs alone. Cross-workspace negative tests required.
- **No synthetic PII resembling real users** in fixtures. Use explicit `is_demo=true`, stable synthetic prefixes, and truthful UI indicators.
- **Never send a complaint or post/moderate on Facebook automatically.** Outbound submission requires explicit authorized approval of exact report version, recipient, attachments and hashes.
- **Never guess commenter identity** from name/username/text. Provider author ID can be null. Use reviewer-visible uncertainty.
- **No direct API keys in browser.** Meta/OpenAI/messaging secrets must be server-side, stored securely, redacted in logs, and never committed.
- **Avoid unbounded resource use:** batch data; no million-record JSON responses, in-memory full scans, unlimited retries, or concurrent API calls without budgets.
- **Schema is not automatically complete ORM.** Original SQL has 22 tables; only a subset is ORM-mapped; `alembic/env.py` deliberately uses `target_metadata=None`. NEVER run Alembic autogenerate or `Base.metadata.create_all()` against production. Review manual migrations.
- **DB migration before feature flag.** `0002_comment_ingestion` must be applied on live Neon and worker deployed before `COMMENT_INGESTION_ENABLED=true`. Do not claim done without checking.
- **Review source provenance** and Bangladesh legal text before citations; model output is not a legal verdict.
- **Current model/price availability is mutable.** Use approved model registry and pricing snapshots, not guessed model names or hardcoded prices.
- **Keep promises honest:** designing for 1M comments ≠ Meta can provide 1M comments ≠ successful 1M-row benchmark.

## Standard engineering task card

```md
ID: SS-PHASE-NNN
Title:
Owner: M1/M2/M3/M4/M5 (one directly responsible)
Collaborators:
Depends on:
Current status: TODO | IN_PROGRESS | IN_REVIEW | CODED | DEPLOYED | VERIFIED | BLOCKED
Current code/files:
Scope / non-goals:
API contract (request, response, auth, errors, pagination):
DB/migration/index:
Security/privacy/threat review:
Cost/usage/retry/idempotency behavior:
Tests + acceptance evidence:
Rollout / feature flag / rollback:
Handoff PR + docs updated:
```

## New engineer acceptance checklist

- Can describe **real Page vs fictional demo Page**, and **real comments vs fictional scan findings**.
- Can trace `POST /ingestion/jobs` to PostgreSQL queue, worker and stored comment API.
- Can explain why Meta public Page owners are not yet generally authorized.
- Can identify responsible person for deployment, AI model routing, evidence/reporting and frontend.
- Can run CI locally or use GitHub Actions and provide commit/PR evidence.
- Can explain pricing: direct provider cost, SafeSphere **30% markup**, customer charge and billing reconciliation.

## Decisions and escalation

Do **not** settle legal authority, paid model pricing, data-retention term, official complaint recipient, WhatsApp approval, or Meta eligibility by guessing. Put it in [decisions register](25_DECISIONS_RISKS.md) and assign M1 with evidence. Unresolved decisions block the dependent release, not unrelated engineering.

## Quick code map

- Backend setup: `backend/app/config.py`; API: `main.py`; auth: `auth.py` / `security.py`; Meta: `facebook.py` / `facebook_service.py`.
- Posts and comments: `posts.py`, `posts_service.py`, `comments.py`.
- Durable jobs: `ingestion.py`, `ingestion_worker.py`; migrations: `backend/alembic/versions/`.
- Demo scan: `scans.py`, `scan_demo.py`; not real AI.
- Frontend pages: `frontend/src/app/`; API client/adapters/query hooks: `frontend/src/lib/api/`.
- CI: `.github/workflows/ci.yml`; original authoritative SQL: `database/SafeSphere_AI_Database_Schema_v1.sql`.

The docs are updated as of the baseline date, **not a live deployment monitor**. Independently check deploy/CI/migrations when taking over.
