# 18 — Every Frontend Page: Current vs Target UI, Actions, Data and Acceptance

**Framework:** Next.js 16 App Router, React 19, TypeScript strict, Tailwind v4, TanStack Query, component primitives; real API client `frontend/src/lib/api/client.ts`, adapters `frontend/src/lib/api/adapters.ts`, hooks `frontend/src/lib/api/queries.ts`. `frontend/src/proxy.ts` checks presence of session cookie for navigation; **backend authorizes API requests**.

## Existing page inventory

| Route | Current implementation | Required target |
|---|---|---|
| `/` | Public landing with real marketing components | Honest current-vs-planned feature descriptions, policy links, safe screenshots |
| `/login` | Login form under frontend route/component | Session validation, rate limit, reset/MFA flow, error handling |
| `/register` | Registration form; new workspace created | Verified email/consent, onboarding, privacy and quotas |
| `/dashboard` | Connected Page status; recent **fictional** scan analytics | Real workspace summary, ingestion/AI jobs, reviewer actions, usage/budget, partial coverage and real vs demo distinction |
| `/posts` | Real cached posts, multi-select, live comment viewer, optional persisted-comment panel; **Start Scan launches fake scan** | Real scan choice, ingestion completion estimates, per-post counts, selected post and comment filters, cost estimate/cap, paginated stored comments |
| `/scans` | History of simulated scans only | Real+demo tabs, actual job statuses, filters, finalization and failure breakdown |
| `/scans/[id]` | Simulated 18-second progress, fictional findings/charts | Real AI progress, source-linked findings, severity/label/language filter, review state, cost details and partial failures |
| `/cases` | `INITIAL_CASES` local fixture; status changes held in state | Backed case list/detail with evidence, reviewer RBAC, timelines, statuses and auditing |
| `/reports` | Hard-coded illustrative report; fake PDF export toast | Real versioned report list/preview/edit/diff/PDF, approval gate and confirmed delivery status |
| `/settings` | Account summary, Page connection/logout | Workspace users/roles, data retention/export/deletion, channel links, budgets, security and notification preferences |

Inspect actual components and routes in `frontend/src/app/` before editing; where route wrappers delegate to auth components, test those components too.

## Proposed new routes (NOT present)

| Route | Owner | MVP purpose |
|---|---|---|
| `/billing` | M5+M1 | per-agent API costs, direct total, SafeSphere 30% markup, taxes/fees, amount payable, budget and invoices |
| `/billing/scans/[id]` | M5+M1 | per-scan token/tool requests and cost reconciliations |
| `/copilot` | M5+M4 | A5 grounded conversation, evidence/context references, tool-use visibility |
| `/policy` | M5+M4 | approved Bangladesh sources, source validity and citations, no legal guarantees |
| `/cases/[id]` | M5+M4 | source-linked incidents, comment/media evidence, human review |
| `/reports/[id]` | M5+M4 | real PDF versions, revisions, comparison, exact approval hash |
| `/integrations` | M5+M2 | Telegram/WhatsApp linking, scopes, status, opt-out |
| `/workspace/members` | M5+M1 | membership and roles, invitations, deactivation |
| `/operations` (restricted) | M1+M5 | job queue/failed states, audit/alerts, provider costs, no sensitive data leaks |

Paths may change with final UX decisions. Document redirects/permissions if they do.

## Page-level functional requirements

### Dashboard

Show authoritative **real vs demo** badges, selected Page identity, connection token status (not plaintext), post count, stored comments, AI-analyzed comments, flagged/reviewed incidents and collection coverage; last successful sync; job backlog; active budget and alerts. Aggregate in API. **No metric from fictional scans can appear in real totals.**

### Posts / comments

Small responsive post cards, selected state, accessible controls, POST sync, live-per-post Meta viewer for bounded investigation, persisted comments for large volume. Provide filters by post/date/language, backend cursor and a max 50–100 items per request. Show source status/partial availability and whether a comment is actually AI-analyzed. Avoid ever holding 1M comments in React state. Start real scan only after ingestion available or explicitly allow partial with warning. Before scan show cost range + cap.

### Scan history/detail

Statuses: queued, ingesting, analyzing, partial, completed, failed, cancelled (mapped to actual backend state); progress counters, incomplete/unknown counts, pending costs, severity distribution and throughput. Server-side search/pagination; blurred offensive text by default, reveal logged, language and evidence links, human confirm/dismiss with reason. Simulated history remains separate and clearly labeled.

### Cases/reports

Case list with status/severity/date/owner and reviewer filter, detail timeline, evidence provenance and source hashes. Report list with version/creator/reviewer, revisions/diff, markdown+PDF preview, referenced official policy source/version, exact approval action and delivery state. Use signed download endpoints, never embedded public evidence URLs. No generic "Approve" that bypasses strong server approval.

### Billing

Period and workspace selector, estimates/finalized labels, per-agent and tool cost breakdown, direct provider cost, 30% markup, tax/fees, invoice amount, spend graph, quota and alert thresholds. Every figure comes from backend decimal amounts with price-version source; only format in browser. All money totals must reconcile to agent rows and distinct events.

### Integrations & Copilot

Verified channel connection, opt-in notification preferences and unsubscribe. A5 chat displays tool evidence references and legal-source links; any draft revision is proposed, never executed as outbound submission. Disable high-risk actions on anonymous/insecure chat context.

### Account, security and privacy

Email verification state, sessions and revoke, MFA where supported, member roles, data export and deletion requests, Page disconnect vs stored-data deletion distinction, privacy and terms, consent/retention. Settings page should not expose env values, provider tokens or credentials.

## UX states mandatory on every data-dependent page

Loading/skeleton, empty, partial, retryable error, access denied, connection revoked, job cancelled, budget exceeded, stale data, no API permission, no available comments, provider outage. Accessible semantic labels and keyboard focus. Support Bangla fonts, international timestamps with user timezone, localization rather than mixing raw locale strings, mobile responsive cards/tables.

## API integration conventions

- Use TanStack Query keys including workspace/connection/filters where relevant; invalidate on create/select/disconnect.
- Typed OpenAPI/Pydantic-derived requests; no proliferation of `any` after contract stabilization.
- Mutations require CSRF and backend RBAC; support abort/cancel and idempotency for expensive work.
- Data lists use server paging rather than fetching all and filtering client-side.
- Do not expose client-side service tokens; error messages sanitized, no raw upstream response bodies.

## Frontend acceptance matrix

1. All pages reflect **real backend data** in live mode and never display mock case/report numbers as actual.
2. Workspace A cannot see B's content by modifying URLs or query strings.
3. Reload retains selected server-side state, review decisions and report versions.
4. 1M synthetic stored comments with virtualized paginated UI: browser memory remains bounded and list interactive.
5. Screen reader, keyboard focus, readable Bangla text, contrast and mobile layouts tested.
6. Redaction by default; sensitive reveal logged; exports authorized and scoped.
7. Cost screen mathematically matches server invoices and model-run ledger; shows estimates separately.
8. API permission denied, Meta revoked, no stored comments or AI worker down result in specific useful states, not misleading green badges.

Owner M5 leads UI; relevant backend DRI must sign contracts. Update screenshots in a private PR using **synthetic** data.
