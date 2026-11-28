# 22 — Test Strategy: Unit, Integration, AI Evals, Security and Million-Comment Load

## Testing pyramid

| Level | Owner | What it proves | Minimum blocking conditions |
|---|---|---|---|
| Unit | feature DRI | normalization, cursors, price arithmetic, validation, prompts output schema | all changed logic covered |
| PostgreSQL integration | M1+DRI | transactions, composite FKs, migrations, dedupe, leases, tenant access | no duplicate/lost work |
| API contract | M1+M5 | Pydantic/OpenAPI and TypeScript compatibility, auth/errors/pagination | no mismatched request/response |
| UI/E2E | M5 | user journeys across Next/FastAPI in staging | no fictional data presented as real |
| AI labeled eval | M3+M4 | precision/recall, severity calibration and multilingual context | meet agreed release thresholds |
| RAG policy eval | M4 | correct sections/current official citations and abstention | no unsupported assertions in report |
| Security/adversarial | M1+peers | auth/IDOR, CSRF, injection, exposed tokens, forged approvals | zero critical findings |
| Load/fault | M1+M2+M3 | 1M-row performance, queue recovery, quotas and economics | agreed p95/SLO/price gate |
| Acceptance | all+owner | complete real-data workflow, review/approval, safe sending | signed release record |

## Present CI

`.github/workflows/ci.yml` already provisions disposable Postgres 16, imports original schema, stamps `0001`, migrates to head, runs Python compile/pytest and Next.js production build. Existing `backend/tests/test_real_comments.py` covers Graph batch normalization/pagination with fake Meta; `test_ingestion_integration.py` covers deduplication, cursor checkpoint/resume/tenant isolation; `test_scans_integration.py` tests **simulated** demo behavior.

**Gaps:** no real-model service tests, evidence/PDF/MCP/billing end-to-end tests, no verified production migration or 1M benchmark.

## Detailed ingestion verification

- Zero comments, one comment, 100, 101, 100k synthetic; Unicode and mixed language.
- Meta returns inaccessible/empty/deleted/edit revisions, null `from`, malformed ID; skip/status counters truthful.
- Repeated cursor, missing cursor, huge cursor, invalid path, auth expired and permissions denied.
- Retry after DB outage, Meta 429, 5xx, timeout, worker killed mid-write; no lost checkpoint.
- Two workers claim different jobs; lease ownership prevents stale commits; no duplicated `provider_comment_id`.
- Requeue same post and another workspace; no data leak or wrong Page token.
- Cross-tenant negative tests for job lookup, stored comments, nested post ID and simultaneous request.
- Distributed limiter fairness under two high-volume and ten low-volume Pages, with mocked provider request budgets.

## Real AI and multilingual evaluation

Create a **human-annotated** corpus stratified across Bangla/Banglish/English/mixed, mild/offensive-but-nonharassing speech, threats, slurs, satire, quoting abuse, targeted attacks, false accusation and context missing. Separate training/dev from frozen holdout. Measure per-label and per-language precision/recall/F1/FPR, AUC where applicable, calibration error, disagreement and abstention. Include prompt injection and personally identifying data. Never include private real commenters' text in public fixtures.

Model releases require versioned model ID, prompt hash, eval run ID, dataset hash, false-negative rates for serious threats and rollback path. Compare cheap routing against premium baseline using **both cost and errors**, not only accuracy. Human review is not automatically a gold truth without adjudication.

## RAG/evidence/approval verification

- Corpus source from approved official URL, verified effective date; remove/repeal source and ensure stale answer is flagged.
- Citation spans must match indexed official passage/section/page; fake section number rejected.
- Evidence snapshot hash remains stable; derived rendering labeled derived; missing timestamp not fabricated.
- Case/report state machine denies invalid transitions and cross-tenant references.
- Approved report cannot be changed in place; version/attachment/recipient modification revokes authorization.
- Concurrent/replayed sender jobs yield at most one dispatch for exact approved package; sent != accepted.
- Telegram webhook forged, replayed update, unlinked group chat and indirect object ID are blocked.
- Billing ledger under concurrent retries remains idempotent; provider cost reconciliation and 30% markup match Decimal expected values.

## Load-testing methodology

Use **synthetic** comments: 10k -> 100k -> 500k -> 1M; random post/author distributions, realistic text lengths/media and skew, multi-tenants, repeated authors/updates, large/outlier blobs, missing ID fields. Seed with bulk generator in **staging disposable DB**, not production. Mock Meta responses with controllable 429/5xx; never attempt to call Meta 10k times in uncontrolled load test.

Measure: ingestion normalized rows/sec, CPU/RAM, DB index size/vacuum, `EXPLAIN ANALYZE` index use, p50/p95/p99 API query latency, queue wait/retry/lease recovery, model tokens/dollars per 1k comments, UI memory/interaction, report generation, backup restore time and per-tenant fairness. Record resource class, sample shape, connection counts, pricing version, bottleneck and cost.

**Initial proposed benchmark goal** (needs M1 review): 50-row stored-comment page p95 <500ms in controlled staging with 1M synthetic rows; no unbounded API/React memory; 0 cross-tenant leaks. Do not claim performance until run IDs/results are linked.

## Required test report template

```md
Release SHA:
Environment/DB revision:
Feature flag(s):
Dataset type (synthetic or authorized real) and size:
Tests run + exact commands/workflow URLs:
Failures, rerun outcomes and skipped tests:
Perf p50/p95/p99, throughput, RAM, DB CPU, provider 429:
AI eval per language + severe-harm false negatives:
Source citation accuracy:
Provider/direct cost, markup, cap tests:
Security/tenant/adversarial tests:
Reviewer and date:
Decision: PASS | PASS WITH LIMITATIONS | BLOCK
```

Acceptance definitions in [28](28_ACCEPTANCE.md); failures should create GitHub issues and keep task state BLOCKED until resolved.
