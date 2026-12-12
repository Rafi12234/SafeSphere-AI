# SafeSphere AI — Engineering handbook

**Architecture baseline:** revised 2026-12-08. Current implementation baseline `8b9c71ed1a23676fbccd503e94e369f059afefe0`; Neon 0009. Accepted new [unified batch contract](18_UNIFIED_BATCH_WORKFLOW.md). This handbook supersedes the old doc/ and technical docs/ trees. It is the authoritative *target design and execution plan*, not proof of deployment. Public legal pages remain at their existing URLs and describe the prototype.

**Start here:** [Product and scope](01_PRODUCT.md) → [Current state](02_CURRENT_STATE.md) → [Architecture](03_ARCHITECTURE.md) → [Implementation roadmap](16_IMPLEMENTATION_PLAN.md). New agents must then read the relevant subsystem and [engineering workflow](17_WORKFLOW_AND_DECISIONS.md), inspect current code and tests, and verify runtime status independently.

| Document | Contents |
|---|---|
| [01 Product](01_PRODUCT.md) | Mission, users, limits, full journey, success |
| [02 Current state](02_CURRENT_STATE.md) | Verified runtime vs code vs planned; code map |
| [03 Architecture](03_ARCHITECTURE.md) | Data flow, services, boundaries, infrastructure portability |
| [04 Database](04_DATABASE.md) | Existing tables, future schema, indexes, migrations |
| [05 Sync and Meta](05_SYNC_AND_META.md) | Backfill, webhooks, reconciliation, rate limiting |
| [06 Media and storage](06_MEDIA_AND_STORAGE.md) | Text/media persistence, assets, secure processing, playback |
| [07 AI execution](07_AI_EXECUTION.md) | A1/A2, model routing, batching, caching, evaluation |
| [08 Incidents and cases](08_INCIDENTS_AND_CASES.md) | A3, human review, grouping and evidence links |
| [09 Policy RAG](09_POLICY_RAG.md) | Bangladesh primary sources, hybrid retrieval, citations |
| [10 Evidence and reports](10_EVIDENCE_AND_REPORTS.md) | A4, evidence custody, PDF, exact-version approval |
| [11 MCP, Copilot and messaging](11_MCP_COPILOT_MESSAGING.md) | Three MCP servers, A5, Telegram, WhatsApp |
| [12 API and UX](12_API_AND_UX.md) | Actual and target endpoints, data-first UI, states |
| [13 Costs and billing](13_COSTS_AND_BILLING.md) | Metering, 30% markup, quota, cost projections |
| [14 Security and operations](14_SECURITY_AND_OPERATIONS.md) | Security, privacy, deployment, deletion, incidents |
| [15 Scale and acceptance](15_SCALE_AND_ACCEPTANCE.md) | Load targets, evaluation, failure and release gates |
| [16 Implementation plan](16_IMPLEMENTATION_PLAN.md) | Dependencies, DRI, done/pending, exact next actions |
| [17 Workflow and decisions](17_WORKFLOW_AND_DECISIONS.md) | Agent instructions, ADRs, risks, merge and change log |
| [18 Unified batch workflow](18_UNIFIED_BATCH_WORKFLOW.md) | One-click UX, sequential page barrier, concurrent modality lanes, edit/new-event handling, acceptance |

### Status convention

**VERIFIED** = observed runtime evidence in the stated environment. **CODED/TESTED** = implementation and relevant tests exist; not a live guarantee. **PARTIAL** = some components exist, missing integration/verification. **TODO** = planned. **EXTERNAL** = provider/legal/business approval needed. **DEMO** = deliberately fictional. Record environment, commit, test results and date for each promotion.

### Reading order for implementation

Current gate G3: keep verified database-first infrastructure and sequential batch barriers. G2 external deployment/Meta/storage gates remain open; G3 model execution and unified launch remain partial. In G3 one click launches A1/A2 as soon as each persisted page arrives; next historical page waits for terminal batch outcomes. Fresh events run in a bounded separate lane; A3 aggregates, A4 prepares reports with Policy RAG, A5 reviews via typed MCP tools. No repeated historical fetch on page visits; no million-comment browser payload; no unchecked complaint sending.

Public information: [privacy](../privacy-policy.md), [terms](../terms-of-service.md), [data deletion](../data-deletion.md). Do not treat this engineering plan as legal terms.

For server-only API keys, read [G3 activation and evaluation checklist](G3_ACTIVATION.md). No provider key alone constitutes approval or evidence of live readiness.

G6 implementation and release preparation: [G6 activation checklist](G6_ACTIVATION.md). WhatsApp is deferred. CI and evidence bundle consistency do not approve production or public rollout.
