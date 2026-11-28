# 25 — ADR Register, Risks, Assumptions and Open Questions

**Decision discipline:** Don't turn an assumption into implemented code or a legal assurance. An ADR contains ID, owner, date, problem, options, decision, reasons, consequences and revisit trigger. Proposed architecture is not silently binding where marked open.

## Accepted baseline decisions (code-backed)

| ID | Decision | Evidence / consequences |
|---|---|---|
| ADR-001 | Keep Next.js + FastAPI + PostgreSQL modular-monolith shape initially | Existing code; extend with independent worker processes rather than rewrite |
| ADR-002 | Use team-owned real authorized Page for trial; fictional demo Page separately labeled | Meta access works for team developer; public Page users are not approved |
| ADR-003 | No hard-coded Page IDs/tokens in new domain logic | workspace/connection/post scoping already in model; follow tenant checks |
| ADR-004 | Durable Postgres queue first, separate worker and cursor checkpoints | `ingestion.py`, `ingestion_worker.py` and `0002`; production activation still unverified |
| ADR-005 | No automatic complaint submission without exact owner approval | Safety requirement; implementation planned, not present |
| ADR-006 | Transparent 30% markup as pricing hypothesis, not 30% margin | User's requested pricing structure; ledger implementation pending |
| ADR-007 | Real AI scans must never mix fictional findings into customer counts | Existing simulated scan path remains distinct |
| ADR-008 | Main original SQL 22-table schema plus manual reviewed migrations | `alembic/env.py` deliberately `target_metadata=None` |

## Open decisions that block dependent work

| ID | DRI | Question / options | Blocked area | Evidence required |
|---|---|---|---|---|
| ADR-009 | M1 | What is official privacy/data retention window per data class, legal holds and erasure? | Public launch, evidence lifecycle | Meta terms, legal advice, documented retention schedule |
| ADR-010 | M3+M1 | Exact currently available model IDs, prices, batch/caching terms, throughput and data-processing posture? | AI router and cost | Official provider docs + tested model call |
| ADR-011 | M1 | Markup **covers all variable costs or AI-only**? Hosting/messaging costs passed separately? | Invoice UI + commercial policy | Written pricing policy and benchmark |
| ADR-012 | M1 | Billing currency, BDT exchange rate source, invoice tax/processing treatment, business merchant eligibility? | Customer payment | Verified legal/accounting/payment provider |
| ADR-013 | M1+M4 | Approved report-submission authority/channels; is email accepted? | External send | Verified current official primary source and agreement |
| ADR-014 | M1 | Meta Business verification route for unregistered students; exact advanced scopes required? | Public Facebook onboarding | Meta's actual review verdict/docs |
| ADR-015 | M2+M1 | WhatsApp Business provider approval, opt-in/templates and messaging pricing? | WhatsApp rollout | Current provider docs/account status |
| ADR-016 | M3 | Default "escalate uncertain" thresholds and budget/accuracy targets? | A1 release | Human-labeled multilingual eval |
| ADR-017 | M2 | Incremental sync strategy, webhook availability and reliable deletion/edited-comment handling? | Data freshness | Meta endpoint tests and reviewed API docs |
| ADR-018 | M1+M2 | When to adopt managed queue/Redis instead of PostgreSQL? | 1M scaling | Job contention/throughput benchmark |
| ADR-019 | M4 | Legal corpus acceptable licence, translation process, primary-source review cadence? | Policy RAG | Source register and qualified reviewer |
| ADR-020 | M1+M4 | Who may approve external report, step-up method, revocation and expiry? | Delivery security | Auth/product/legal approval rules |
| ADR-021 | M1+M5 | Paid tier/subscription or usage-only billing; whether users see underlying provider prices? | Pricing page, support | Customer research, accounting feasibility |
| ADR-022 | M1 | Platform data-processing geography/vendor disclosures, legal contracts? | Public compliance | Actual vendor account, hosting region, legal review |

## Risk register (risk levels proposed, not audited)

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Meta denies public advanced access/business verification | public onboarding blocked | build private trial, document external gate, no scraping bypass | M1 |
| Meta pagination/rate limits prevent full Page coverage | missing comments / misleading metrics | coverage indicators, per-Page governor, historical/incremental sync | M2 |
| AI incorrectly flags innocent speaker | reputation/legal harm | uncertain class, human review, calibrated eval, correction workflow | M3 |
| Bengali/Banglish quality lower than English | unfair classification and missed abuse | language-stratified corpus/thresholds, linguistic review | M3 |
| Wrong identity linkage | false repeat-offender allegation | stable provider IDs only, unknown identity category | M2+M3 |
| Legal policy changed/outdated | invalid report claim | current approved official corpus, effective dates, citation verifier | M4 |
| Unapproved email to authority | safety/legal/privacy breach | outbound default-off, exact version approval gate, independent sender | M1+M4 |
| Unexpected AI cost at scale | financial loss | budget reservations, cheap routing, real ledger, cap enforcement | M1+M3 |
| 1M DB query/bloat/locks | outage, cost | index/EXPLAIN, bounded pages, load tests, staged migrations | M1+M2 |
| Secrets or comments exposed | privacy/security breach | scoped secrets, tenant checks, logging redaction, incident response | M1 |
| Worker not actually deployed | queues never finish | health check + live smoke evidence and board gate | M1 |
| Billing mismatches provider invoices | disputes | usage snapshots, immutable correction entries, reconciliation | M1 |
| Telegram/WhatsApp account spoofing | sensitive review leaks | verified identity linking and authenticated review links | M2+M1 |
| New engineer changes DB incorrectly | data loss | onboarding rule, reviewed migrations and backups | M1 |

## Issue escalation / ADR template

```md
ADR-###
Date / proposer / decider:
Current state and evidence (code, docs, Meta response):
Problem and non-negotiable constraints:
Options A/B/C and security, financial, privacy tradeoffs:
Chosen option (if approved):
Why:
What stays explicitly undecided:
Required tests and rollback:
Revisit when:
Links to PR, official source, benchmark:
```

## Known unresolved technical items

Live Render background worker and `0002` migration not independently verified; real AI model choices/costs not selected; image/media access unknown; retention periods unspecified; exact official authority recipient unverified; user team roster names unassigned; no public Meta approval; 1M benchmark absent. These should remain visible as blockers on [26](26_STATUS_BOARD.md).

An AI agent must never "resolve" these by generating a plausible name, price, email address, law citation, or approval status.
