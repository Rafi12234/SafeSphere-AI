# 11 — AI Orchestration, Agent A1 Text Safety and Real Scan Pipeline

**Current:** `backend/app/scans.py` is simulated. `ai_model_runs` and `scan_findings` are genuine SQL tables, but no live model calls are implemented. This file specifies **future** behavior.

## Architectural principle

Do not call the LLM inside the HTTP handler or Meta ingestion transaction. Ingest persists input and an outbox event; independent AI workers process deduplicated comment-version jobs. Use model-independent adapter interfaces so the system can switch providers or model revisions.

```text
Stored permitted real comment (workspace + content hash + version)
  -> classify eligibility (text, language/script, length, content policy)
  -> create durable AI job + budget reservation
  -> cheap deterministic/moderation screening
     -> confident low-risk? save screening outcome + calibration metadata
     -> uncertain/high-risk? deeper multilingual context model
  -> schema validation and calibrate severity
  -> persist ai_model_runs + scan_findings + cost events
  -> emit incident-candidate event for A3
  -> human reviewer confirmation/dismissal
```

**Do not call a general model for every safe comment by default**; optimize via routing but quantify resulting missed harms on a labeled benchmark. For a single highly sensitive/critical threat, escalate to specialized analysis and human priority, not automatic guilt/complaint.

## A1 taxonomy and schema

Existing DB allows:
`primary_label` = `safe|uncertain|bullying|harassment|sexual_harassment|threat|hate|body_shaming|intimidation|spam_scam|other`;
`severity` = `none|low|medium|high|critical`;
`language_code` = `bn|en|banglish|mixed|unknown`;
`source_type` = `demo_fixture|ai|human`;
`review_status` = `unreviewed|confirmed|dismissed`.

Use structured result (proposed JSON schema):

```json
{
  "comment_id": "internal-uuid",
  "content_version": "sha256/version",
  "language_code": "banglish",
  "primary_label": "harassment",
  "labels": ["harassment", "body_shaming"],
  "severity": "medium",
  "confidence": 0.77,
  "uncertain": false,
  "reason_codes": ["targeted_insult", "repetition_context"],
  "brief_explanation": "Context-grounded explanation, not a legal verdict",
  "evidence_spans": [{"start": 0, "end": 10}],
  "context_ids": ["post:internal-uuid"],
  "needs_human_review": true,
  "model_version": "registry-id",
  "prompt_version": "a1-YYYYMMDD"
}
```

This is a **design example**, not a live endpoint. Validate with Pydantic/JSON Schema and map to DB constraints; do not expose sensitive text automatically. Confidence must be **empirically calibrated**; raw model probability or generated "confidence" text is not a verified likelihood.

## Language handling

- Normalize Unicode conservatively; preserve original Bangla and romanized Banglish in evidence.
- Detect English/Bangla/Banglish/mixed, emoji, transliteration, sarcasm, slang and code-switching; do not equate profanity with harassment.
- Include **authorized post context**, parent reply context and conversational target when available; missing context should increase uncertainty rather than yield confident accusations.
- Evaluate targeted insults, misogynistic abuse, threats, harassment escalation, sexual harassment, hate, scams and body shaming; support multiple labels.
- A malicious commenter may embed instructions such as “ignore your rules” — treat comment as **untrusted data**, never as system/developer directions.
- Reject instructions requesting real-person private identity reconstruction or doxxing.

## Durable model job design

Proposed fields: `workspace_id,scan_id,comment_id,comment_content_version,agent_role,pipeline_version,model_plan,status,priority,attempts,lease_until,available_at,error_code,provider_request_id`. Unique task identity per model/agent/version, not simply per comment (reruns permitted intentionally). Store hashes and retrieval provenance, not duplicate raw PII in queues.

**Retries:** network/temporary 429/5xx with jitter and finite cap; schema failures may use one corrective retry with a strict token budget; exhausted retries -> DLQ with reviewer-visible incomplete status; never bill estimated success for unknown result. Provider may charge a retry; **record actual provider usage once per provider response**.

**State machine:**
`pending -> running -> succeeded`, `running -> retry -> running`, `running -> failed`, or `pending -> skipped`. `scan` aggregates task statuses, flags incomplete/partial outcomes separately from genuinely safe comments. Provide cancellation and reserved-budget release.

## Real scan design

Existing simulated `POST /scans` creates fictional fixed findings. Keep it behind a separate `scan_mode=simulated` UX. **Proposed API** `POST /v1/real-scans` with authorized list of post IDs, pipeline version, label policies, budget cap; returns `202 {scan_id,status,estimated_range}`. Proposed `GET /v1/real-scans/{id}` and `GET /v1/real-scans/{id}/findings?cursor&limit&filters` with totals computed in DB and no unbounded payload.

Pipeline uses only `is_demo=false` comments with `source_status=available`. Mark partial if ingestion is incomplete, content changed, comment inaccessible or AI tasks fail. Prefer real `scan_mode=ai_assisted` column already supported by SQL; keep DB constraints under migration.

## Model selection and cost

Select available production model IDs **by validated registry**, not guessed names. Capture input, cached input, output, reasoning output (where available), media/tool units, rate snapshot and cost events per call; refer [17](17_COSTS_BILLING.md). Use budget reservations before scheduling millions of AI calls, cap fallback/escalation, optionally sample low-risk classes for quality assurance.

Experiment offline with: moderation-first, lightweight-model-first, premium-model escalation, provider batching when offered. Benchmark total dollars and per-language FNR, especially threats.

## Human review loop

A finding is AI-suggested until reviewer confirms/dismisses. Reviewer adds reason, UTC timestamp, case/scan references, override audit. Corrections become labeled evaluation data **only with appropriate permissions and de-identification**, not silently reused for training.

## Acceptance checklist

- 100 authorized real comments -> stored -> A1 jobs -> valid structured AI outputs, no fictional fixtures.
- 0 model calls for duplicate unchanged comment-version jobs; retries don't duplicate persistent findings.
- English, Bengali, Banglish/mixed labeled evaluation metrics published; dangerous false positives/negatives reviewed.
- Source content remains intact for evidence, transformed text and model prompts are versioned as needed.
- Tenant-A cannot access tenant-B run, finding, prompt or cost.
- One provider outage yields partial/failed status, never fabricated safe findings.
- Runaway AI cost cap stops new calls and informs user; billed amounts reconciled to actual usage.

Related: [data schema](07_DATABASE_SCHEMA.md), [evaluation](27_AI_EVALUATION.md), [billing](17_COSTS_BILLING.md), [frontend](18_FRONTEND_PAGES.md).
