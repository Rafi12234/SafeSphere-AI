# 26 — Living Team Execution Board (Update Every PR)

**Snapshot created:** 2026-11-28, code baseline `9e3fed1`. **This is not automatically synchronized with GitHub Issues/Render/Neon.** Fill assignee names after each person confirms role. Use [roadmap](05_ROADMAP.md) for detailed acceptance per ID.

**Status legend:** WORKING LIMITED, CODED/TESTED, PENDING LIVE, TODO, IN_PROGRESS, IN_REVIEW, DEPLOYED, VERIFIED, BLOCKED EXTERNAL. **Never write DONE without linked evidence.**

## Current stable code / release truth

| Feature | Status | Evidence | DRI |
|---|---|---|---|
| Account/workspace + basic auth | CODED/TESTED | `auth.py` and tests | M1 |
| Own authorized Page connect and selection | WORKING LIMITED | prior team successful live Page OAuth | M1/M2 |
| Published real Page posts | WORKING LIMITED | `posts.py`, authorized team Page | M2 |
| Read real comments for selected posts | WORKING LIMITED | PR #5, screenshot showing seven comments on two selected posts | M2/M5 |
| Durable ingestion queue, worker and DB migration | CODED/TESTED | PR #6, CI on migration/postgres tests | M1/M2 |
| Live Neon revision `0002` | **VERIFIED** | 2026-11-29 (commit `2f1d776`): backup child branch created; stamped `0001_baseline` over 22 original tables; `alembic upgrade head` -> `0002_comment_ingestion`; verified `comment_ingestion_jobs`, `author_display_name`, and keyset/queue indexes on `neondb` | M1 |
| Live Render ingestion worker | **PENDING LIVE** | Must identify running worker and exact deploy SHA | M1 |
| Actual persisted real-comment trial | **PENDING LIVE** | Requires one verified job completing and stored rows queried | M2 |
| Simulated scan/finding/incident UI | DEMO ONLY | `scans.py` plus fake fixture; no model calls | M3/M5 |
| A1–A5 + RAG/MCP + messaging + PDF + billing | TODO | no completed end-to-end code | Assigned per roadmap |
| General unrelated Page onboarding | BLOCKED EXTERNAL | Meta Advanced Access/business eligibility | M1 |

## Task-level status board

| ID | Owner | Depends | Current task status / action |
|---|---|---|---|
| SS-001 | M1 | main | **VERIFIED (2026-11-29):** backup branch created; stamped `0001_baseline`, upgraded to `0002_comment_ingestion`, verified tables/columns/indexes on `neondb` (`2f1d776`) |
| SS-002 | M1+M2 | 001 | **PENDING LIVE:** create Render worker, check logs/health |
| SS-003 | M1 | 002 | TODO: privacy review, activate feature flag on API+worker |
| SS-004 | M2 | 003 | TODO: real Page -> persisted Neon, dedupe/restart smoke |
| SS-005 | M5 | 004 | TODO: verify persisted-comment UI states |
| SS-006 | M2 | 004 | TODO: shared Meta rate governor |
| SS-007 | M2 | 004 | TODO: incremental edit/delete/thread/media sync |
| SS-008 | M1+M2 | 006–007 | TODO: additional indexes/revisions/outbox/counters |
| SS-009 | M5 | 008 | TODO: server-first large comment viewer |
| SS-010 | M1 | 008 | TODO: auth/CSRF/retention/RBAC hardening |
| SS-011 | M1+M2 | 006–010 | TODO: chaos/tenant test and baseline benchmarks |
| SS-012 | M1+M3 | 008 | TODO: durable AI jobs, pipeline registry |
| SS-013 | M1 | 012 | TODO: cost event ledger + pricing and budgets |
| SS-014 | M3 | 012 | TODO: A1 taxonomy/structured outputs |
| SS-015 | M3 | 014 | TODO: Bangla/Banglish/English labeled eval set |
| SS-016 | M3 | 012–015 | TODO: real A1 model calls and stored findings |
| SS-017 | M1+M3 | 016 | TODO: real scan state machine/API |
| SS-018 | M5 | 017 | TODO: real scan UI/filters/metrics |
| SS-019 | M3+M2 | 016 | TODO: A2 media and visual analysis |
| SS-020 | M3+M4 | 016,019 | TODO: A3 incident grouping/review |
| SS-021 | M5 | 018,020 | TODO: real incident triage UI |
| SS-022 | M4+M1 | 020 | TODO: case/evidence vault |
| SS-023 | M4 | 022 | TODO: source-verified Bangladesh policy corpus |
| SS-024 | M4+M1 | 023 | TODO: hybrid RAG index and versioning |
| SS-025 | M4+M3 | 024 | TODO: citation verifier/RAG eval |
| SS-026 | M4 | 022,025 | TODO: A4 report writer/versioned PDF |
| SS-027 | M5 | 022,026 | TODO: case/report UI backed by real APIs |
| SS-028 | M2+M4+M1 | 021,025,026 | TODO: 3 authorized MCP tool boundaries |
| SS-029 | M4+M3 | 028 | TODO: A5 Copilot |
| SS-030 | M2+M1 | 029 | TODO: Telegram secured linking/revision loop |
| SS-031 | M2+M1 | 030 | TODO: WhatsApp Business separately approved |
| SS-032 | M4+M5 | 026,029,030 | TODO: versioned owner feedback/review |
| SS-033 | M1+M4 | 032 | TODO: exact-hash approval + authorized outbound |
| SS-034 | M5 | 032,033 | TODO: approval and delivery UX |
| SS-035 | M1 | 013,034 | TODO: quotas/reconciliation/invoices |
| SS-036 | M1+M5 | 035 | TODO: per-agent +30% dashboard |
| SS-037 | M1+M2+M3 | 011,017 | TODO: monitoring/SRE |
| SS-038 | M1+M2+M3+M5 | 037 | TODO: 10k/100k/500k/1M synthetic load |
| SS-039 | M1+M4 | 033,038 | TODO: security/privacy/e2e signoff |
| SS-040 | M1 | 039+external | **BLOCKED EXTERNAL:** public Meta permissions |
| SS-041 | ALL | 039/040 | TODO: private release; public release separately |

## Weekly status report template

```md
Week starting (Asia/Dhaka):
Current release SHA / CI:
Last deployed frontend/backend/worker SHA:
Neon alembic revision:
Real Page smoke (authorized, redacted):
Tasks verified this week (IDs/PRs/tests):
Tasks in review:
Blockers with owner and next decision:
Open security/privacy/rate/cost risks:
AI eval and RAG quality:
Budget spent, expected next week:
Next week highest-priority 3 tasks:
```

## How to update this file

Every merged PR changes task status to `CODED/TESTED` with PR URL. The release owner separately changes to `DEPLOYED` with exact environment/commit and `VERIFIED` with smoke test/metrics. A doc-only roadmap PR updates planning but **not feature completion**. Create actual GitHub issues for `SS-001..` as work begins; those numbers are not GitHub issue numbers.

**Immediate next priority:** `SS-002 -> SS-003 -> SS-004 -> SS-005` (`SS-001` verified), then `SS-012/SS-013/SS-014` after ingestion hardening gates.
