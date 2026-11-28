# 28 — Definition of Done, Quality Gates and Full-Project Completion Matrix

**Principle:** code exists != CI passed != deployed != verified != secure != public permission granted.

## Five independent states per feature

1. **Specified:** task/owner/contract/security/DB/billing known.
2. **Implemented:** code merged under reviewed PR with tests.
3. **Deployed:** target environment running exact compatible release, migrations applied.
4. **Verified:** real test or reproducible staging acceptance with screenshots/log IDs/metrics, no critical blockers.
5. **Public-ready:** legal/Meta/WhatsApp/regulatory/privacy and operational requirements met, where relevant.

A feature may be deployed but remain blocked from public release. Use [status board](26_STATUS_BOARD.md) with explicit evidence.

## Core private prototype (five agents) release gates

| Gate | Must be true | Owner |
|---|---|---|
| **G0 Saved real data** | Authorized own Page -> posts -> comments -> Neon with durable restart, tenant isolation, no duplicates; migration and Render worker live | M1+M2 |
| **G1 Secure ingest** | rate/throttle guard, incremental/partial coverage, safe IDs, privacy/retention baseline and rollback tested | M1+M2 |
| **G2 A1 accuracy** | real text results persisted, Bangla/Banglish/English eval pass with review thresholds, no fictional data | M3 |
| **G3 Real scans** | selected posts -> actual saved comments -> AI jobs -> real findings/UI; async and budgeted | M3+M5 |
| **G4 A2/A3** | supported media assessed safely, credible incidents linked to verified identities/evidence and human reviewed | M2+M3 |
| **G5 Evidence** | real cases, private evidence provenance, hash and review record; no fabricated content | M4 |
| **G6 RAG** | verified versioned Bangladesh sources, hybrid retrieval, citations validated, abstentions | M4 |
| **G7 A4 reports** | actual PDF/report versions/diffs/downloads with reliable cited evidence and review | M4+M5 |
| **G8 MCP/A5** | typed least-privilege tools, authenticated grounded Copilot, no unrestricted action tool | M4+M1 |
| **G9 Messaging** | Telegram verified user link, revision loop, secure links; WhatsApp tested if included in trial definition | M2+M5 |
| **G10 Final approval** | exact report+recipient+attachment strong owner approval, idempotent outbox; delivery only on independently validated channel | M1+M4 |
| **G11 Costs** | actual per-agent provider cost, other direct costs, 30% markup, budget caps, billing data reconciles | M1+M5 |
| **G12 Ops/security** | backup/restore, privacy/deletion, alert/incident response, CI/E2E/tenant and threat tests pass | M1+ALL |
| **G13 Scale demonstration** | 500k and 1M **synthetic** rows tested with documented SLO/throughput/cost/memory, not assumed Graph availability | M1+M2+M3 |
| **G14 Private signoff** | own Page use case completed end-to-end, audit + limitations reported, five owners sign | ALL |

A private hackathon demonstration may intentionally defer actual external email or WhatsApp until the official channel/provider is verifiably available. That is a **documented limited demonstration**, not literally "all production features complete."

## Public SaaS additional gates

- Verified actual Page owner without app developer/tester role can authorize via appropriately approved Meta scopes.
- Business/operator verification where required, terms/privacy/platform deletion, security and actual third-party service contracts.
- Customers can independently register, verify identity, assign teammates, set budgets, export/delete data and understand billable cost.
- Rate/retention/authorization controls work across many tenant Pages, not just the team-owned Page.
- Real email/WhatsApp delivery enabled **only for channels officially allowed**, with support and compliance process.
- Full load, SRE, security, privacy and qualified legal review; customer support and incident escalation on call.

## Entry criteria for a PR

Issue ID, owner, dependencies unblocked, API/schema design reviewed, security and price effects recorded, independent test plan, rollback/flags known.

## Merge acceptance checklist

- [ ] Feature behavior uses real data only where claimed, no demo/test leakage.
- [ ] No UI claim that implies a missing backend operation.
- [ ] Unit/Postgres integration and negative cross-workspace tests for relevant endpoints.
- [ ] Existing migrations preserved; new manual migration reviewed on staging.
- [ ] Provider tokens/PII redacted; permissions checked in backend; CSRF for writes.
- [ ] Durable retry/idempotency for paid/external calls; finite retry caps.
- [ ] AI/RAG returns valid typed output with source provenance/uncertainty.
- [ ] Usage events and budget effect test, including 30% markup where applicable.
- [ ] Documents `doc/` and board updated, with exact changed paths and rollback.
- [ ] Peer review + CI passes.
- [ ] Staging and real-data smoke recorded if the change is asserted live.

## End-to-end acceptance (one authorized Page)

1. Owner logs in; sees only own workspace.
2. Connects authorized real Page and selects two posts with real comments.
3. Runs persistent ingestion and sees rows saved; restarts worker, verifies resume/no duplication.
4. Sets spending cap, launches real A1/A2 scan; actual provider usage recorded; progress and partial states honest.
5. Reviews flagged comments; dismisses false positives; sees A3 incidents based only on reliable identity links.
6. Opens a case, preserves source evidence and verifiable hashes.
7. Retrieves relevant current Bangladesh official policy sections and citations.
8. A4 drafts PDF; owner requests changes in Telegram, A5 proposes and A4 regenerates version.
9. Owner reviews exact version/recipient and explicitly approves; if verified official channel unavailable, exports manually **without claiming delivery**.
10. Checks billing dashboard: per-agent costs, direct total, SafeSphere 30% markup, taxes/fees, amount payable; totals reconcile.
11. Tests deleting/revoking access, unauthorized workspace reads, provider outages, budget exhaustion.
12. Reviews 1M synthetic load report; confirms no unbounded frontend payloads and reasonable capacity.

## Release signoff template

```md
Release version/SHA/environment:
CI and load-test/eval report URLs:
Database Alembic revision + verified backup:
Meta actual scopes + own Page smoke (IDs redacted):
Real AI agents active and evaluated:
Report/approval/outbound safe gate:
Money ledger reconciliation/markup test:
Security/privacy/retention review:
Known limitations and external blockers:
M1 signature/date:
M2 signature/date:
M3 signature/date:
M4 signature/date:
M5 signature/date:
Private release PASS/BLOCK:
Public release PASS/BLOCK (separately):
```

A 100% complete claim requires specifying **which target**: private complete workflow vs public SaaS (external Meta and official delivery gates). No arbitrary percent progress based on file count.
