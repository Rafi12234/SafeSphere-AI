# 17 — Agent-Level API Cost, User Dashboard and SafeSphere 30% Markup

**Current:** original `ai_model_runs` has `input_tokens,output_tokens,estimated_cost_usd`, and `usage_ledger` counts units/credits. There is **no live provider-cost reconciliation or actual customer billing code yet**. Everything below is **proposed design**.

## Billing entity and attribution

- **Invoice to workspace**, the primary paying customer. `user_id` records which member launched spending, not separate invoice payer unless product decision changes.
- Track cost at `workspace -> scan/job -> agent (A1…A5) -> model request + tool action`. Use stable IDs to prevent double attribution.
- Agents: A1 text, A2 vision, A3 incident, A4 evidence/report, A5 copilot. Other direct costs: embeddings/reranking, PDF/object storage, email/messaging, database/worker compute. Expose them separately or as documented service categories.
- Classify **provider billed/estimated**, internal absorbed (free trial/failed product behavior), customer billable and waived/refunded events separately.

## Core formulas — a 30% **markup**, not 30% margin

For a text API call priced per million tokens:

```text
uncached_input = total_input - cached_input   [if provider usage semantics support it]
call_cost = (uncached_input * price_uncached_in
            + cached_input * price_cached_in
            + output_tokens * price_out) / 1_000_000
            + separate tool / media / request charges
```

Include provider-specific cache write, audio/image/video, batch mode, region and tool billing only when applicable. Never treat every tool or modality as a generic token. Use the **response's actual usage**, not pre-call estimate, where available. Keep precise `NUMERIC/Decimal`, rates and settlement snapshot in USD (or provider billing currency).

```text
C_agent = SUM(eligible provider cost events attributed to that agent)
C_direct = SUM(all distinct billable direct provider/service costs)
SafeSphere_markup = ROUND(C_direct * 0.30, currency_rounding_at_invoice)
Subtotal = C_direct + SafeSphere_markup
Total_due = Subtotal + applicable_taxes + disclosed_external_fees
```

**Do not charge RAG tools twice** if the same underlying model/provider request was initiated by A4/A5; a call is recorded once with attributed owner. Rate depends on which cost categories are included in markup; decide and state clearly in pricing policy.

**Example, illustrative, not live rates:**

| Category | Direct USD |
|---|---:|
| A1 Text | 5.00 |
| A2 Vision | 3.00 |
| A3 Incident | 2.00 |
| A4 Report | 1.00 |
| A5 Copilot | 1.00 |
| Other metered services | 1.00 |
| **Direct cost** | **13.00** |
| 30% markup | **3.90** |
| **User subtotal** | **16.90** |

A direct cost of $100 with 30% markup is $130 charged: **gross margin on revenue = $30/$130 = 23.08%**, before fixed overhead/fees/taxes. If team actually wants a **30% margin**, selling price = direct_cost / 0.70, not direct_cost ×1.30. Adopt **markup 30%** unless product leadership decides otherwise.

## Proposed immutable monetary ledger

Create a reviewed migration for `pricing_catalog`, `cost_events`, `budget_reservations`, optional `invoices`, `invoice_lines`, `payment_events`. Never mutate historical billable cost event to retroactively apply today's prices; post corrective credits/refunds as new linked entries.

**cost_events minimal columns:**
- identity: `id,workspace_id,user_id,scan_id,job_id,comment_id(optional),agent_role,provider_request_id,tool_call_id,idempotency_key`.
- source: `provider,model,model_version,processing_mode,region,price_catalog_version,provider_response_status`.
- units: `input_tokens,uncached_input_tokens,cached_input_tokens,cache_write_tokens,output_tokens,reasoning_tokens,images,frames,embedding_units,tool_calls,other_units` (nullable where provider doesn't expose).
- money: `provider_cost_currency,provider_cost_decimal,estimated_vs_actual,customer_billable,markup_rate_at_event,charge_decimal`.
- accounting: `created_at,finalized_at,reconciliation_status,invoice_id,correction_of_event_id,reason`.
- metadata: **redacted**, never full raw prompts or user PII.

Unique key must avoid charging one provider result twice when workers retry persistence; if provider generates *two genuinely billable requests* for one logical job, record both with distinct provider call IDs. Track unknown charged failures for reconciliation, not fictional zero.

## Pricing catalog

Rate snapshots must contain provider/model/mode, unit type and unit price, effective-from/to, source URL, pricing version, currency, tax treatment and owner verification date. Do NOT hardcode model prices in UI or this doc: pricing/available models change. Official OpenAI reference: [API pricing](https://developers.openai.com/api/docs/pricing). Provider usage and organization cost statements may require reconciliation. [OpenAI cost/usage API](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs).

If billing in BDT, store selected FX source/time/rate, amount and currency for invoice; ensure local tax, payment-provider and business registration obligations are reviewed. No assumed exchange rate or legal tax statement is authoritative.

## Prevent surprise charges at 1M comments

1. Pre-scan **range** estimate based on actual average token/media mix, routing thresholds, model choices and cache hit rates, with clear uncertainty.
2. Set per-scan, daily, monthly and workspace **hard ceilings**; user signs off cost cap.
3. Reserve estimated upper bound before creating expensive jobs; ensure concurrency uses DB atomic reservation and consistent charge budget.
4. Workers compare current committed costs + reservations before each provider request; stop/mark partially completed rather than exceed ceiling.
5. Show live **estimated** charges, pending provider reconciliation and final amounts separately; warn at 50%, 80%, 95% and cap.
6. Free-tier, internal trial, failed/waived calls and promotional credits must have documented treatment. Hard cap retry count and premium escalation calls.
7. Respect provider limits; never make provider API keys available to customers unless implementing an explicitly documented BYOK mode.

## User dashboard: exact views

**Overview:** Period selector, total processed, current budget/remaining, provider direct cost, 30% service fee, tax/fees, due/paid, estimated vs finalized badge, last update.

**Agent breakdown:** rows A1–A5, other services, each showing total input/cached/output tokens or modality counts, successful requests, errors, average per-comment cost and direct provider cost. Drill to scan and period; never expose third-party PII beyond authorized need.

**Per scan:** posts/comments processed, incomplete, A1–A5 cost, provider savings from caching/batching, time elapsed, budget cap and remaining, cost trends and invoice lines.

**Admin:** provider reconciliation mismatch, top spenders, cost alerts, rate catalog change, queue backlog, unpaid invoices, fraud/abuse detection, controls to pause jobs.

Only backend computes pricing; frontend formats authoritative decimal strings. Use stable server-side rounding and explicit invoice currency.

## Validation / acceptance tests

- $13 direct -> $3.90 markup -> $16.90 subtotal; verify markup vs margin.
- Cache hit and output token cases with price/version snapshots; multiple models and tool charges.
- Two workers persisting same provider response produce **one** event; two distinct paid retry requests produce **two** provider-cost events.
- Failed/unknown billable call status captured; reconciliation changes through correction, not silent overwrite.
- Tenant A cannot query tenant B's spending.
- Concurrent AI jobs cannot exceed a $N cap via race condition; cancel releases reservations.
- Estimate clearly labeled; provider bill and internal ledger reconciled within configurable tolerance.
- FX, tax and decimal rounding reproducible from historical invoice snapshot.
- UI 30% fee visible separately, not mislabeled as "commission charged by OpenAI".

## Cost-optimal design (not a shortcut past accuracy)

Batch when provider supports it, cache public policy texts by version, avoid reclassifying unchanged comments, short prompts, cheap-first model with calibrated escalation, bound media frames, reuse embeddings, avoid per-comment legal RAG, store summary aggregates. Any savings measure must be checked against harmful false-negative rates.

**Decision required:** whether markup covers only AI APIs, all variable direct costs, or AI+messaging+storage; whether tax/FX/processing fees are passed through; when invoices finalize; merchant/legal readiness for public billing. Record in [25](25_DECISIONS_RISKS.md).
