# 05 — Master Serial Roadmap: Dependencies, Detailed Tasks and Acceptance

**Goal:** complete private end-to-end solution first, then optional regulated/public onboarding. Every ID is a proposed **issue/task**, not proof of implementation. Ownership is M1–M5 per [team](04_TEAM_WORKFLOW.md). Details in module docs.

## Dependency graph

```text
P0: 001 activate ingestion -> 002 harden ingest -> 003 data/security contracts
            |                               |
P1: 004 AI queue+metering -> 005 A1 Text -> 006 real scan UI
            |                  |                  |
            +-> 007 A2 media -> 008 A3 incidents -+
                                       |
P2: 009 evidence/cases -> 010 policy RAG -> 011 A4 reports
                                   |           |
P3: 012 MCP boundaries -> 013 A5 copilot -> 014 messaging
                                         \       |
                                          015 approval+delivery
P4: 016 operations+quotas -> 017 load/abuse tests -> 018 public approvals
```

## Gate G0 — Ingestion production activation (PR #6 coded, not known live)

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-001** | M1 | current main | Backup Neon; inspect `alembic_version` and actual original schema, migrate safely to `0002_comment_ingestion`; record verified revision. |
| **SS-002** | M1+M2 | 001 | Create Render background worker from `main`; correct secrets, resource limits, health and restart policy. |
| **SS-003** | M1 | 002 | Review privacy/retention; turn `COMMENT_INGESTION_ENABLED=true` on API+worker with rollout gate. |
| **SS-004** | M2 | 003 | Fetch real team-owned Page comments to Neon, verify correct text/times/optional author IDs, reconnect failure and no duplicates. |
| **SS-005** | M5 | 004 | Validate queue/status/stored-comments UX, empty/retry/failed states, clear data-source labels. |

**Gate:** end-to-end real Page -> stored row -> saved UI survives refresh, with step-by-step deployment and rollback evidence.

## Gate G1 — Make ingestion robust (data before AI)

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-006** | M2 | 004 | Global+per-Page Meta budget controller using server-observed limits and headers; retry/backoff, finite caps, DLQ/manual resume. |
| **SS-007** | M2 | 004 | Incremental sync strategy: changed/new/deleted/unavailable, thread parent IDs, last-seen, media metadata, provenance. |
| **SS-008** | M1+M2 | 006,007 | Reviewed migrations, indexes, content revisions, outbox, data-quality/partial coverage markers and unique/new/updated counters. |
| **SS-009** | M5 | 008 | Replace unbounded live client accumulation; server-keyset pagination, filters, safe disclosure, virtualized rows. |
| **SS-010** | M1 | 008 | Tenant enforcement, encryption rotation, strict write CSRF, user verification/session controls, deletion/retention, back-up/recovery drills. |
| **SS-011** | M2+M1 | 006-010 | Failure injection tests; worker kill/restart/lease expiry, throttling and tenant isolation; baseline load profiling. |

**Gate:** repeatable ingest under partial failure; no cross-tenant leak; visible data-coverage limitations.

## Gate G2 — Real AI core

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-012** | M1+M3 | 008 | AI job/outbox schema, per-comment content hash/version, idempotency, model registry and policy, distributed budgets. |
| **SS-013** | M1 | 012 | Monetary usage ledger and price-version table; provider-cost tracking, 30% markup, reserve/limit/reconcile design. |
| **SS-014** | M3 | 012 | A1 taxonomy and JSON Schema; multilingual Bangla/Banglish/English preprocessing, batch pipeline, safety/uncertain behavior. |
| **SS-015** | M3 | 014 | Annotated evaluation corpus; precision, recall, FPR, language stratification; threshold calibration and prompt injection tests. |
| **SS-016** | M3 | 012-015 | Implement A1 real model calls with retries/fallback, token accounting, versioned findings, human escalation. |
| **SS-017** | M1+M3 | 016 | Real scan endpoints and state machine; async progress from DB; incomplete errors and provenance. |
| **SS-018** | M5 | 017 | Separate "Start real scan" from demo; real dashboard/history/detail, filters, review and cost estimate. |
| **SS-019** | M3+M2 | 016 | A2 supported image/GIF/video frame ingestion, OCR, secure media storage and vision models; unavailable content flagged. |
| **SS-020** | M3+M4 | 016,019 | A3 cross-post incident grouping: verified author IDs only, severity/escalation, reviewer state machine, reproducible clusters. |
| **SS-021** | M5 | 018,020 | Real flagged comments, media view, incident triage/review, corrected metrics, safe text reveal. |

**Gate:** actual comment -> real model run -> persistent, attributable classification -> human-reviewed incident; no demo data leakage.

## Gate G3 — Evidence/RAG/reports

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-022** | M4+M1 | 020 | Real case CRUD, evidence snapshots, integrity hashes and custody, private object store, retention permissions. |
| **SS-023** | M4 | 022 | Bangladesh primary policy source register (URL, issuer, effective date, language, licence/verification). |
| **SS-024** | M4+M1 | 023 | Document parsing, sections/chunks/embeddings, FTS + pgvector, freshness/version/reindex, hybrid retrieval/reranker. |
| **SS-025** | M4+M3 | 024 | Source-grounded answer and citation verifier; adversarial evaluation and abstention. |
| **SS-026** | M4 | 022,025 | A4 evidence/report writing; versioned HTML/PDF, citation/source manifest, attachment hash and review state machine. |
| **SS-027** | M5 | 022,026 | Cases UI, compare reports/diffs, download PDF, evidence view, reviewer sign-off interactions. |

**Gate:** real incident -> reviewed evidence -> correctly cited, versioned exportable PDF, no false legal conclusions.

## Gate G4 — MCP/Copilot/messaging/approval

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-028** | M2+M4+M1 | 021,025,026 | Social, Safety/Evidence and Policy MCP logical servers, typed tool ACL, audit, budgets, injection resistance. |
| **SS-029** | M4+M3 | 028 | A5 Copilot: grounded incident Q&A, planning and draft/revision requests, no direct send capability. |
| **SS-030** | M2+M1 | 029 | Telegram integration: verified owner linking, webhook verification, notification/draft preview, feedback; safe deep links. |
| **SS-031** | M2+M1 | 030 | WhatsApp Business adaptation, official approvals/templates, 24-hour/session rules and consent as required. |
| **SS-032** | M4+M5 | 026,029,030 | Multi-turn versioned feedback and owner dashboard/chat review; exact report hash, recipient and attachment manifest. |
| **SS-033** | M1+M4 | 032 | Approval gate + outbound outbox; recipient registry verified, no-auto-send default, idempotent delivery, proof of sending. |
| **SS-034** | M5 | 032,033 | Approval/revoke status UI; audit of who approved, when, exact recipient and version; no misleading acceptance status. |

**Gate:** Telegram/website review -> new version -> strong approval -> safe enabled send or manual export only.

## Gate G5 — Operations, 1M load and launch

| Task | Owner | Depends | Deliverable / objective exit |
|---|---|---|---|
| **SS-035** | M1 | 013,034 | Budget caps, ledger reconciliation/invoice status, taxes/payment design, optional payment provider, abuse/fraud controls. |
| **SS-036** | M1+M5 | 035 | Customer billing page: per-agent, scan, period, direct cost, 30% markup, other pass-through, total due, statuses. |
| **SS-037** | M1+M2+M3 | 011,017 | OpenTelemetry/traces/metrics, alerts, DB/worker performance, model failure/cost, operational dashboards, disaster recovery. |
| **SS-038** | M1+M2+M3+M5 | 037 | Synthetic 10k/100k/500k/1M comment load + query plans, per-page fairness, AI processing budget and UI load. |
| **SS-039** | M1+M4 | 033,038 | Security/PII/legal review, incident response and DSAR/deletion, backup restore, retention, E2E acceptance, accessibility. |
| **SS-040** | M1 | 039 + external | Meta business/public permissions (Advanced Access), app review, compliance, unrelated Page authorization test; no bypass. |
| **SS-041** | all | 039/040 | Private trial release signoff; separately public launch signoff. Versioned release notes, support handover, rollback. |

## Sequencing rules

- Parallelize *independent* tasks only: M2 can work on incremental sync while M3 prototypes evaluation and M4 inventories verifiable primary sources, but do not deploy A1 until job/ledger schema is reviewed.
- No billing before accurate meter and idempotent events; no report sending before approval/test; no public Meta user onboarding without appropriate access.
- G0 and G2 are the highest business-value gates. Avoid premature microservices and 1M-row optimizations without benchmarks.
- For each row create a GitHub issue/PR and update [26 status board](26_STATUS_BOARD.md), including blocker/verification links. Suggested IDs are planning IDs, not actual GitHub issue numbers.
