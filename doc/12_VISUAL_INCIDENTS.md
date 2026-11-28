# 12 — A2 Visual Safety and A3 Incident Analyst

**State:** proposed. DB `comment_media`, `incidents`, `incident_findings` exist in original SQL, but source modules for live multimodal analysis/incidents do not.

## A2 — Visual Safety

### Supported scope

Only media returned legitimately for authorized Page posts/comments or content supplied by an authenticated user with a lawful processing basis. Types: image, GIF, approved video frames. Respect Meta field/token permissions, expiry, no bypass/scraping, no "all media" promise.

### Pipeline

```text
eligible comment/media record -> metadata MIME/size/duration/permissions
 -> queue media task with workspace + comment reference
 -> allowlisted fetch or authenticated upload, max bytes, MIME sniff, virus scan
 -> private quarantine object, SHA-256, original source/capture timestamp
 -> dedup eligible object, controlled decoding
 -> image OCR / perceptual text / frame sampling with limits
 -> model output: label, severity, localized explanation, uncertainty, evidence ref
 -> persist provenance, ai_model_runs, scan_findings and cost event
 -> human review, A3 event
```

Do not embed unlimited video frames; define per-upload size, sampled seconds, frame count and image resolution caps. Avoid arbitrary URL fetching/SSRF: provider-only preapproved host/fetch rules, no redirects to internal networks, strict content-type validation, malware/decompression-bomb defenses. Hash file bytes; keep original and derived frames linked, and enforce per-workspace quotas.

**Unknown content:** media inaccessible/expired/unsupported leads to `not_analyzed` with reason; it must not become "safe". Use OCR confidence and human visual review for severe cases.

### Multimodal result (proposed)

`media_id, comment_id, modality, language, detected_text, harm_labels, severity, confidence_calibrated, evidence_frame_offsets, model_version, prompt_version, human_review_required, provider_usage_event_ids`. Store a text-only summary for UI but maintain actual evidence object references securely.

### A2 acceptance

- Image containing Bangla abusive overlay detected and cited to exact original comment/media hash, with no automatic accusation.
- Video/GIF task enforces frame cap and budget even if input is huge.
- Unreadable/corrupted/unauthorized media never silently classified.
- Separate testing of innocuous memes, satire, contextual quotes, false-positive rates.

## A3 — Incident Analyst

### Inputs and identity limits

Consume **confirmed or model-suggested** A1/A2 findings and verified data-quality fields, post IDs and source timestamps. Stable author graph requires provider `author_id` (or verified equivalent); a missing ID yields an **unattributed pattern**, not a named repeat-offender. Same display name, emoji or similar text is not reliable identity evidence.

### Grouping logic

1. Filter out confirmed false positives; separate `unreviewed` from `confirmed`.
2. Group by `workspace_id, connection_id, provider_author_id` when available, time window and post.
3. Calculate flagged comment count, distinct affected posts, category mix, time concentration and escalation; use SQL aggregations/materializations for large datasets.
4. Detect potential coordinated patterns based on independent behavioral evidence; present as **suspected coordination**, not definitive coordination.
5. Generate candidate incident summary and link `incident_findings`; human reviewer approves/dismisses each.
6. Snapshot A3 algorithm/model version, window, inputs, thresholds and exclusions for reproducibility.
7. On comment deletion, AI correction or author identity loss, update incident state and evidence caution; do not silently leave stale allegations.

### Suggested severity and incident workflow

`observing -> flagged -> in_review -> resolved/dismissed`. A single credible urgent threat may warrant priority review independently of repeat count. "Critical" is a triage category; never treat it as a judicial determination.

To avoid misleading repeated-account claims, design:
- **Verified repeat actor:** stable provider identity appears across multiple posts.
- **Possible related pattern:** text/timing may correlate, identity not established.
- **Anonymous/incomplete:** cannot determine repeat identity; omit repeat-account count or mark unknown.

### Proposed endpoints

`GET /v1/incidents?status&severity&cursor`;
`GET /v1/incidents/{id}` (evidence + timeline);
`POST /v1/incidents/{id}/review` (optimistic version, reviewer, decision/reason);
`GET /v1/incidents/metrics` (aggregated, tenant-scoped). All require authenticated RBAC; actions auditable.

### A3 acceptance

- Stable author with repeated reviewed harassment across real posts creates one incident with source-linked findings.
- Two comments whose only shared feature is display name do **not** merge as a person.
- Retries and rescans do not double-count comments or incidents.
- Human dismissal updates dashboard and future report drafts.
- Severity and language distributions remain consistent with verified underlying findings.
- Anonymous content and inaccessible media are explicitly flagged as incomplete.

### Cross-cutting

Keep actual media in private object storage, never expose long-lived URLs. Avoid model-generated personal characteristics, sensitive profiling or legal determinations. Audit access and preserve data minimization; refer [security](20_SECURITY_PRIVACY.md), [evidence](15_EVIDENCE_REPORTS.md), [QA](22_TEST_PLAN.md).
