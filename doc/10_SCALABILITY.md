# 10 — Engineering for 500,000 to 1,000,000 Comments

**Goal:** handle large stored/processed datasets and many authorized tenants without redesigning domain records. **Not achieved yet:** no 500k or 1M performance benchmark and no guarantee Meta supplies that many accessible comments.

## Workload math (planning only)

At `limit=100`, **500k comments = at least 5,000 Graph responses** and **1M = at least 10,000** if all API pages are full. Empty/partial pages, retries, deleted/hidden comments, rate limits, and Meta's pagination behavior increase requests or prevent completion. Processing a million comments through an LLM one by one could be far costlier than retrieving them. Measure token/ media mix before pricing.

## Performance design by layer

### Meta/ingest

- Queue via Postgres first (already coded): one job per workspace/connection/post; `FOR UPDATE SKIP LOCKED` leases; one page per transaction; idempotent upsert.
- Introduce a distributed rate governor before increasing worker count: per Page, app, token and account budgets, adaptive delays based on Meta errors/usage headers; fairness for smaller tenants.
- Use finite bounded retries, DLQ, alarms, no busy loops or infinite pagination. Recheck connection authorization after every page. Pause jobs when privileges revoked.
- Track coverage uncertainty, incremental watermarks, page latency, response counts, provider errors and skipped records.
- An appropriate queue upgrade (Redis stream / managed queue) is optional; only if Postgres job contention dominates measured latency. Keep event schema portable.

### PostgreSQL

- **Current:** unique `(connection_id,provider_comment_id)`, scoped composite FKs, `ix_social_comments_real_post_keyset` after migration.
- **Next:** add `(workspace_id,post_id,published_at DESC,id DESC)` for chronological reads; match indexes to `WHERE workspace_id AND ...`, test null timestamps and stable tie-breakers.
- Use keyset cursor encoded + signed with query parameters/snapshot; query max 50–100 rows; never `OFFSET 500000` or `COUNT(*)` repeatedly in hot user actions.
- Connection pool sizing must fit Neon's available limits; use database/provider-supported pooling and prevent each worker process from opening many idle DB connections.
- BULK insert/upsert one Graph page at a time; avoid N+1 author queries, enforce existing uniqueness, validate table and index bloat.
- Partitioning is **optional after profiling**; cross-partition uniqueness and existing composite FKs require deliberate migration design.
- High-volume immutable model histories may belong in partitioned run/ledger tables before comments; retention + vacuum strategy needed.

### AI pipeline

- Separate AI queue from ingestion to avoid model latency and quotas blocking API fetches.
- Record content hash/version; skip unchanged comments; handle batch-based preprocessing and model batching only when supported.
- Multi-tier routing: deterministic redaction/language checks and cheap moderation first; escalate uncertain or severe candidates to higher-quality reasoning; sample safe negatives for quality control. Never turn classifier skip into false safe verdict.
- Rate/budget governor across API provider projects; reservations before starting large jobs, partial completion on cap. Record actual usage including retries; caching with privacy-aware TTL and hashed content; no cross-tenant raw content cache without review.
- A2 media separately scheduled (video frame caps/object size caps); A3 aggregation by verified IDs uses SQL or batch jobs, not 1M-model-context prompts.

### Frontend and analytics

- Paginated server filters/search, virtualized rows, masked abuse by default; only request the visible page.
- Render aggregate counts from DB projections/materialized counters; not by sending 1M findings to React.
- Poll job summaries at modest intervals, slow/pause when hidden; stream progress via SSE only if justified.
- Use pagination/saved filter tokens for export, async report creation and short-lived signed object downloads.

### Reliability/SRE

- Per-tenant quotas and caps; backpressure when DB/model provider slows; dead-letter queue, replay tools, alerts and trace correlation across job->model->report.
- Configure worker graceful shutdown and restart; leases > max Graph request and DB processing; monitor reclaimed jobs and stale leases.
- Backups, restore drills, data deletion and rate-limited public endpoints are mandatory before public launch.

## Target benchmark plan

| Dataset | Verify | Pass criteria (to be measured and signed by team) |
|---|---|---|
| 1k / 10k | correctness, unicode, no dupes, resumed cursor, tenant isolation | zero lost/unauthorized records |
| 100k | multiple-post fair scheduling; explain analyze; memory/time | no full data collection in browser; bounded process RAM |
| 500k | sustained DB ingestion + concurrent pagination + model queue | monitor throughput and cost, no catastrophic latency growth |
| 1M | index size, response latency, worker restart, restore, cost/quotas | numerical SLOs agreed **before** test and verified under representative conditions |
| Multiple tenants | 20+ synthetic workspaces, correlated bursts | zero cross-tenant leaks, fair work distribution, no head-of-line starvation |
| Fault injection | Meta 429/5xx, DB drops, worker crash, 1% malformed | no cursor skip, bounded retries, auditable partial state |

### Proposed initial measurable service targets (NOT validated SLOs)

- Stored-comment API: p95 under 500 ms at 50 rows during controlled 1M-row DB benchmark; tune after baseline.
- Queue enqueue: p95 under 1 s when database healthy.
- 0 confirmed cross-tenant data leaks; 0 duplicate provider comment rows after replay.
- Every external API invocation has request ID, price estimate, budget and retry outcome; automatic spend cap enforced.
- Healthy staging worker must recover expired jobs after restart within configured lease+polling window.

These are **engineering hypotheses**, not current SafeSphere performance claims. Synthetic load never proves Meta will expose all real comments.

## Capacity and cost estimation workbook (create later)

For an intended workload, measure average text bytes, index multiplier, media GB, retention duration, AI token input/output distribution, model escalation %, cache hit %, page fill fraction, worker capacity, Meta effective request allowance, database IOPS/storage, network egress and object storage. Calculate 10th/50th/90th percentile cost scenarios; convert to billable price using [17](17_COSTS_BILLING.md).

## Scale-up decision thresholds

First optimize indexes, batching, connection pools and concurrency limits. Add Redis/managed queue **only** on measured Postgres pressure. Add read replicas/materialized summaries only when read traffic warrants it. Partition only after testing FK/unique/cursor behavior. Re-architect into independent services only when operational isolation benefits exceed coordination overhead.
