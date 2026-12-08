# 16 — A–Z implementation plan and living status board

**Current gate:** G2 incremental synchronization and scalable storage. Existing real live multimodal retrieval works on the controlled Page, schema updated; local worker and initial persisted viewer verified; SS-008 versioned storage is the current implementation task. Do not start real AI on live browser fetches. Planning IDs preserve original SS-001–041 where applicable; SS-042+ added for explicit storage, webhooks and scale-first architecture. IDs are not actual GitHub issue numbers. Status as of 2026-12-07, update each PR. DRI roles defined in [workflow](17_WORKFLOW_AND_DECISIONS.md); names unassigned unless team confirms.

## Completed baseline (G0)

| ID | Status | Deliverable/evidence |
|---|---|---|
| BASE-01 | VERIFIED limited | Local login, workspace, own Page OAuth and real post retrieval |
| BASE-02 | VERIFIED limited | Text/replies, tester names/IDs, comment permalinks; avatar API tested, not app enrichment |
| BASE-03 | VERIFIED limited | Image/GIF rendering and video retrieval/playback per user; PR #9/#10/#11 merged, CI passed |
| BASE-04 | CODED/TESTED | Durable queue/worker, scoped upserts, stored API, optional feature flag |
| BASE-05 | DEMO | Scan simulation and placeholder cases/reports; not real intelligence |
| SS-001 | VERIFIED | Production Neon 0003 via direct SQL, backup + unchanged counts; no live ingestion verification |
| BASE-06 | PARTIAL | CI setup, Vercel/Render deployment architecture; latest runtime/deploy status recheck |

## G1 — Persistent database-first core (immediate)

| Task / DRI | Status | Depends | Deliverable and exit criterion |
|---|---|---|---|
| SS-002 M1/M2 | VERIFIED locally (startup log, PR #13); hosted deployment pending | 001 | Start one local worker; configure separate deployed worker only after staged smoke; same DB/config, restart/health verified |
| SS-003 M1 | VERIFIED local activation; full retention review/public release pending | 001,002 | Review retention/privacy, enable flag on API+worker in controlled environment; document rollback |
| SS-004 M2 | VERIFIED initial local ingestion; repeat job not independently observed, CI replay tested | 003 | Enqueue real Page comments, verify DB counts/IDs/text/media metadata; repeat no duplicates; crash/resume |
| SS-005 M5 | VERIFIED local saved viewer/reload per user; error-state E2E pending | 004 | Saved viewer/status works after reload, errors/partial visible; no Meta calls on stored read |
| SS-008 M1/M2 | CODED — CI and live migration/parent field smoke required | 004 | Versioned comments, sync state, parent refs, content fingerprints, distinct counters, scoped keys, outbox and reviewed DDL |
| SS-009 M5 | CODED — CI and live 0004/0005 migration + browser smoke pending | 005,008 | DB-first UI, chronological cursor/filters, bounded list/virtualization; old live viewer diagnostic |
| SS-010 M1 | CODED — session revocation, origin enforcement, cancellation, retention/deletion request; purge and operational checks pending | 008 | Authorization/CSRF/retention/revocation/deletion, secrets rotation, backup restore |
| SS-043 M2 | CODED — scoped opt-in avatar cache and manual URL provenance; live permission test pending | 008 | Real profile metadata enrichment cache only if permitted; manual profile URL provenance, unknown IDs not linked |

**Next exact actions:** SS-008 migration 0004 must be applied via reviewed direct SQL with API/worker stopped and verified backup before starting new code. Restart, reingest the controlled post and verify version/outbox/counter/parent behavior. SS-009 follows code acceptance. 2026-12-08 Neon showed 1 completed job, 7 real comments (4 text, 1 image, 1 GIF, 1 video), no duplicate groups, 3 attachments, 7 linked authors/permalinks. User confirmed reload; only one job independently observed. CI covers replay, not proof of second live job.

## G2 — Incremental, media, reliable tasks and scale baseline

| Task / DRI | Status | Depends | Deliverable and exit |
|---|---|---|---|
| SS-006 M2/M1 | CODED — shared Graph gateway, cooldown and pacing; coordinated live activation pending | 004 | Central Graph gateway usage headers, shared app/Page budget, fair scheduling, cooldown, bounded retry |
| SS-007 M2 | CODED — bounded reconciliation and opt-in scheduler; verified webhook changes pending | 006,008 | Scheduler/delta strategy, new/edit/remove/unknown, stale-event reconciliation and cursor recovery |
| SS-042 M2/M1 | TODO | 006,008 | Verified Page webhook challenge/signature, durable inbox dedup, event replay, pages_manage_metadata test; fallback scheduler if blocked |
| SS-044 M1/M2 | TODO | 008,010 | S3-compatible private storage adapter, schema asset/occurrence/derivatives, validated download/size/hash/TTL, cleanup |
| SS-045 M2/M5 | TODO | 044 | Stored media playback from own object storage, thumbnails, GIF/video source availability, no repeat Meta fetch |
| SS-046 M1/M3 | TODO | 008 | Transactional outbox dispatcher, bounded separate job pools, lease fences and retry/dead-letter |
| SS-011 M2/M1 | TODO | 006–010,042,044,046 | Fault injection, throttling, tenant isolation, crash/replay, baseline load |
| SS-047 M1/M5 | TODO | 009,011 | 100K/500K/1M synthetic DB/ingest benchmark, fix query plans, record environment, no real Meta load |
| SS-048 M5/M1 | TODO | 008,009 | Precomputed post counters, progress/poll/SSE, unique/processed distinction and coverage reconciliation |

## G3 — AI engine A1/A2/A3

| Task / DRI | Status | Depends | Deliverable and exit |
|---|---|---|---|
| SS-012 M1/M3 | TODO | 008,046 | AI jobs/results version keys, model registry, structured outputs, queue/priority and reuse contract |
| SS-013 M1 | TODO | 012 | Actual unit/cost ledger, current pricing snapshots, atomic reservations, 30% markup, budget tests |
| SS-014 M3 | TODO | 012 | A1 multilingual taxonomy/preprocessing/context and output schema |
| SS-015 M3 | TODO | 014 | Labeled evaluation corpus, benchmark candidate models, precision/recall/FPR, calibration, prompt injection |
| SS-016 M3 | TODO | 013–015 | Real A1 efficient model, microbatch/Batch adapter, live vs historical, idempotent per-comment result, escalation |
| SS-019 M3/M2 | TODO | 044,046,012,013,015 | Real A2 image OCR+vision, GIF timed frames, video frames/audio/OCR/transcript and fusion; partial coverage, caching |
| SS-017 M1/M3 | TODO | 016,019 | Real scan orchestration from stored versions, async progress and cost; no fictional result in real scan |
| SS-018 M5 | TODO | 017,048 | Real scan/history/dashboard, filters and cost estimate; clearly separate demo |
| SS-020 M3/M4 | TODO | 016,019 | A3 incremental scoped grouping, review state and evidence links, no name-only inference |
| SS-021 M5 | TODO | 018,020 | Real finding/incident/media review UI, corrections and safe disclosure |
| SS-049 M3/M1 | TODO | 016,019 | AI throughput and unit-cost benchmark via mocks and approved real sample, batch quality test; 1M budget scenario |

## G4 — Evidence, Bangladesh RAG and reports

| Task / DRI | Status | Depends | Deliverable and exit |
|---|---|---|---|
| SS-022 M4/M1 | TODO | 020,044 | Real cases, selected snapshots, hashes/provenance, custody and retention |
| SS-023 M4 | TODO | policy research may parallel G1 | Approved Bangladesh official primary source register, effective dates and rights |
| SS-024 M4/M1 | TODO | 023 | Parser/chunks/FTS+pgvector, versioned index, hybrid retrieval |
| SS-025 M4/M3 | TODO | 024 | Citation verification, freshness and abstention, adversarial eval |
| SS-026 M4 | TODO | 022,025 | A4 report writer, versioned Bengali-capable PDF, manifest/hash, source citations |
| SS-027 M5 | TODO | 022,026 | Cases UI, evidence preview, PDF download, report comparison/review |

## G5 — MCP, A5, notifications and approved delivery

| Task / DRI | Status | Depends | Deliverable and exit |
|---|---|---|---|
| SS-028 M2/M4/M1 | TODO | 012,021,025,026 | Three typed logical MCP servers; Social read tools may develop earlier after G1; scoped ACL, audit and injection tests |
| SS-029 M4/M3 | TODO | 028 | A5 grounded copilot, bounded tools, revision proposals, no send capability |
| SS-030 M2/M1 | TODO | 029 | Telegram link/verified inbox, notification/feedback, safe deep links |
| SS-031 M2/M1 | EXTERNAL/TODO | 030 | WhatsApp Business integration subject to provider approval/templates/consent |
| SS-032 M4/M5 | TODO | 026,029,030 | Multi-turn review and immutable new report versions |
| SS-033 M1/M4 | TODO | 032 | Step-up exact package approval, audited manual export default, supported delivery only if verified official channel |
| SS-034 M5 | TODO | 032,033 | Approval/revoke/receipt UI, distinguish sent vs accepted; negative tests |

## G6 — Commercial readiness and release

| Task / DRI | Status | Depends | Deliverable and exit |
|---|---|---|---|
| SS-035 M1 | TODO | 013,034 | Reconciled ledger, caps, invoice/correction/payment/tax review |
| SS-036 M1/M5 | TODO | 035 | Billing UI per-agent totals, 30% markup, cap/actual vs estimate |
| SS-037 M1/M2/M3 | TODO | 011,017 | Observability, alerts, recovery/backup restore, SLO measurements (instrument early) |
| SS-038 M1/M2/M3/M5 | TODO | 047,049,037 | Full 100K/500K/1M + 10M aggregate synthetic, UI/DB/media/AI pipeline, fault and budget tests |
| SS-039 M1/M4 | TODO | 033,038 | Security/PII/legal/retention review, deletion, recovery, accessibility, end-to-end acceptance |
| SS-040 M1 | EXTERNAL/deferred | 039 + approvals | Public Meta permissions/verification/app review, unrelated authorized Page test; not private prototype blocker |
| SS-041 all | TODO | private: 039; public: 040 plus commercial/provider gates | Private release signoff then distinct public release signoff; external unavailable transport explicitly labeled |

### Dependency and completion policy

Parallel research/eval possible before runtime gates; do not enable model calls before storage, cost, privacy and job safeguards. No public rollout before SS-040. Manual export sufficient where official submission unavailable. Architecture design complete as planning, execution not complete. Each PR must include task ID, changed files, schema/API/security/cost impacts, tests, rollout/rollback and status evidence. Update this board and change log in workflow doc. A task is not VERIFIED until relevant runtime evidence exists, not merely CI. Owner may reprioritize with recorded ADR.

2026-12-08 SS-009 adds per-selected-post DB status and filter-bound chronological cursors, 50-row browser pages, explicit history refresh, diagnostic-only live viewer. CI covers no-provider DB reads, scope/revocation, ties/NULL dates, invalid cursors and bounded navigation. After merging, live DB must apply 0004 then 0005 with processes stopped; confirm browser smoke before G2.

SS-010 adds 0006 session revocation and lifecycle request schema. Existing sessions must sign in again. Retention is owner-selected review policy, not automatic expiry enforcement; request disconnects/cancels work and records pending review, never claims physical deletion. Credential rotation, restore drill and approved deletion processing remain operational gates. Live Neon 0004/0005 applied and verified: 27 tables, 37 comments (7 real), no active jobs or duplicates. Existing versions still 0 at check; SS-008/009 live smoke remains outstanding.

SS-010 also implements explicit owner/password-confirmed local purge for disconnected prototype Pages after review, refusing evidence/object/analysis dependencies. No actual production deletion, backup purge or external deletion occurred.

SS-010 merged PR #16 and 0006 applied directly to Neon (29 tables, 37 comments incl 7 real preserved). SS-043 adds 0007, on-demand Page-scoped avatar metadata behind disabled-by-default feature flag, 24h success/denial cache and 15min retry cooldown, user-supplied URL provenance without matching inferred identity. No automatic enrichment or bulk scraping. G1 code implementation complete when CI passes; live 0004+ browser refresh/version smoke, permitted author lookup, security runtime/retention/restore/rotation gates still pending. G2 gateway development may proceed without enabling public or unreviewed provider features.

G2 begins with SS-006 0008 shared app/Page pacing and usage cooldown. Live 0007 applied (37 comments/6 authors preserved, no enrichment performed). Gateway is off until API+worker set META_GATEWAY_ENABLED=true together; default local spacing 250ms app/1000ms Page, not Meta quota. CI verifies no network call on denial, header parsing and cross-Page budget, monotonic cooldown, retry deferral. One-page queue fairness remains baseline; weighted scheduling, full BUC mapping, exact quota and load validation remain pending.

SS-007 0009 adds bounded provider-order windows, explicit coverage and per-post schedules, once-only continuation recovery; no since or newest-first assumption. User confirmed session hotfix; Neon 0008 showed 7/7 versioned comments, 2 gateway buckets and 1 active session, no unfinished jobs. Live 0009 activation/smoke pending. Actual remote deletion and event ordering need SS-042; absence never marks deleted. No automatic schedules enabled. G1 operational restore/retention and provider author/parent smoke still pending.
