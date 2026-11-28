# 29 — Operations, SLOs, Metrics, Alerts, Cost and Maintenance

**Status:** instrumentation/ops requirements; no verified production SLO dashboard. Start lightweight with Render service health/structured logs and Postgres job metrics; introduce distributed tracing as services mature.

## Operational owners

M1 = infrastructure, database, incident coordination and billing; M2 = Meta connector/ingestion throughput; M3 = model processing, eval drift and spend; M4 = evidence/RAG/report integrity; M5 = frontend UX/telemetry. During trial establish primary and backup duty; do not promise 24/7 response until staffed.

## Observability minimum

Every request/job/tool/delivery event should carry `request_id,trace_id,job_id,workspace_id` (workspace ID pseudonymous; avoid exposed user email), state, time, attempt, model role and sanitized error class. **Never log** full tokens, Graph URLs carrying access token, passwords, complaint text, private evidence, invoice payment credentials or chat payloads indiscriminately.

**Metrics** (suggested names, not yet implemented):

| Area | Metrics and dimensions | Action |
|---|---|---|
| Meta | `meta_requests_total` by endpoint/status, 429/403/190, latency, usage-limit headers | backoff/reauth alerts |
| Queue | `ingestion_jobs_pending/running/retry/failed`, oldest age, lease reclaimed, failed pages | worker scale/incident |
| Data | unique comments created/updated/deleted, invalid records, coverage %, source-stale age | integrity reconciliation |
| Database | connection pool used, CPU, storage/index bloat, slow query p95, deadlocks, backups | tune/restore |
| AI | jobs by role/status, tokens input/cached/output, errors/timeouts, cost per 1k, fallback %, eval drift | throttle/switch model |
| RAG | source age, retrieval recall, citation verifier failures, no-answer rate, vector index freshness | manual source review |
| Reports | draft/approved versions, hash mismatch, pending owner review, unauthorized send attempts | freeze/safety check |
| Messaging | verified/unlinked channels, webhook failed/replayed, delivery receipt, opt-out latency | retry/revoke |
| Billing | charged vs provider cost, unreconciled, budget reservations, 30% fee math, unpaid | finance investigation |
| Frontend | authenticated API errors, render latency, empty/partial states, accessibility defects | UX investigation |

## SLO policy (to agree before advertising)

- Request latency by user route: p50/p95/p99 for 50-row comment pages under measured load.
- Job freshness: time from enqueue to first claim, backlog age and completion by size class; don't promise fixed Meta ingestion time.
- AI classification: time per batch, success/partial outcome, critical review alert latency.
- Reporting: draft generation time bounded by job queue; downloadable artifact integrity.
- Availability: use measured per-service uptime, synthetic monitors and error budget only when operational owners staffed.

**Proposed internal initial benchmark:** 50-row stored-comment page p95 below 500ms on controlled 1M synthetic rows; **not a verified SLA**. Final SLO numeric commitments require measured baseline and cost tradeoffs.

## Alert policy (proposed)

- **Page permission/access errors**: 403/190 burst -> pause affected connection, prompt reauth; do not spam Meta.
- **Rate limit**: sudden 429/usage spikes -> shared governor reduce concurrency, alert M2.
- **Job backlog/lease**: persistent pending age and stale leases -> worker restart/DB health; investigate before scaling.
- **DB issues**: exhausted connections, migration drift, backup failure, high latency -> M1 and feature flag off if needed.
- **AI spending**: reservations near budget, bill mismatch, tool loop -> stop new calls; alert M1/M3.
- **Security**: cross-tenant forbidden accesses or sensitive report download anomaly -> high-severity review.
- **Outbound**: any attempted send lacking exact approval -> immediately disable sender and incident.
- **Policy source**: important source outdated/withdrawn -> mark citations stale and stop new assertions.

Start alerts on documented thresholds with team-set values, then tune; avoid needless paging fatigue.

## Scheduled maintenance

- Daily trial: check job queue, failed/retry, Meta permission status, provider billing reconciliation and DB/worker health.
- Weekly: security/dependency updates, model cost deltas, label feedback, source review backlog, backup check, report/delivery integrity samples.
- Monthly: restore drill, retention/deletion audits, account access review, model evaluation holdout, synthetic performance sample.
- On every release: exact deploy SHA/CI, Alembic revision, worker health, feature flag state, smoke, rollback instructions.

## Cost operations

- Avoid scaling worker count blindly; idle always-on workers have hosting cost, AI models have provider costs and third-party messaging may incur charges.
- Track tenant-unit economics: `direct_provider_cost + variable_storage/compute + support/processing`; compare to revenue with **30% markup**, distinguish markup from margin.
- Token and modality usage from provider response; reconcile snapshots to provider cost statements and correct via ledger events.
- Set per-tenant hard limits and notifications before enabling big scans; provider retry storms cannot breach hard cap.

## Capacity-playbook pattern

1. Identify bottleneck from metrics: Meta limits, DB index/connection, model quota or UI.
2. Reproduce in staging with synthetic workload; get plan/trace, resource/cost.
3. Optimize query/batch/cache/index first; verify security and data correctness.
4. Increase resources/parallelism within platform limit only after performance evidence.
5. Document baseline, change, regression and rollback in ADR and PR.
6. Update target numbers and team budget, not just "faster" in changelog.

## Privacy and data deletion operational metrics

Track verified deletion requests, response/fulfillment status, database/object storage/index/cache purge, backup expiry, source-revocation jobs and legal hold status. Do not invent legal deadlines; comply with confirmed jurisdiction/provider rules.

## Hand-off to a new on-call person

Read [current state](02_CURRENT_STATE.md), [status board](26_STATUS_BOARD.md), [deployment](21_DEVOPS.md), [incident response](24_INCIDENT_RESPONSE.md), recent PRs and alerts; verify runtime workspace and secrets through secure platform access, **never private credentials in chat**.
