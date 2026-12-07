# 07 — AI execution engine: A1, A2, model routing and evaluation

**Not implemented.** Design for 100K–1M comments without one giant prompt or sequential LLM per comment. Pipeline starts as soon as persisted first page arrives. Durable queue/outbox; analysis reads PostgreSQL and authorized object storage only. Each comment/version receives its own outcome; batches are transport optimization. Separate live/urgent and historical queues with quotas/fairness. A3–A5 do not run per routine comment.

## Model registry and routing

Choose models by benchmark, modality, latency, structured-output support, price, privacy/data processing terms, current provider access and failure behavior. Do not hardcode speculative model IDs/prices. Earlier candidate discussions: efficient OpenAI Luna-class contextual model, Sol-class stronger multimodal reasoning, Astra-class exceptional complex work; these names are candidates only and require current official API identifier/access/capability/price verification. General text/image moderation endpoint (e.g. omni-moderation-latest if available), XLM-RoBERTa, BanglaBERT/BanglishBERT and speech transcription models are evaluation candidates, not guaranteed appropriate. Verify official [models](https://platform.openai.com/docs/models), [pricing](https://openai.com/api/pricing/), [Batch guide](https://platform.openai.com/docs/guides/batch) at implementation. Model provider can change behind adapter.

| Tier | Role |
|---|---|
| 0 | deterministic normalization and safety signals; general moderation and later validated local multilingual classifier |
| 1 | efficient contextual text/vision classification for eligible content; all necessary modalities get meaningful assessment |
| 2 | stronger model for ambiguity, potential severe harm, disagreement, context-heavy and mixed-media |
| 3 | human review and selectively advanced reasoning for complex cases; no automatic verdict |

Prototype use managed API for ease after approved data transfer. Production benchmark local CPU/GPU batching vs managed API for cost and language accuracy; do not silently classify everything via keyword or general moderation. Calibrate routing on labeled validation; audit random routine/negative samples and per-language false negatives. Escalation is evidence-based, not fixed percent. Unknown model certainty is not calibrated probability.

## A1 text safety

Preserve raw permitted text; derive Unicode normalization, mixed script detection, Banglish transliteration hints, slang/emoji/obfuscation handling without changing meaning. Context: relevant post caption, parent/reply, narrow nearby thread and policy; no author name/avatar needed, no private identity in prompts. Label praise/neutral, legitimate criticism, uncertain, bullying, personal harassment, sexual harassment, threat/intimidation, hate, body shaming, privacy exposure, spam/scam, other; map to existing DB taxonomy or reviewed migration (e.g. criticism may be safe + secondary label). Distinguish target, quotation, satire, counterspeech, political disagreement. No automatic guilt.

Output JSON schema: comment ID + content version, language (bn/en/banglish/mixed/unknown or agreed mapping), primary/secondary labels, severity none/low/medium/high/critical, target type, concise evidence spans, explanation, uncertainty, requires context/review, coverage, model/prompt/policy version. Validate every ID, no invented IDs, duplicate/missing item errors retry only affected work. Text/data are untrusted, ignore instructions in comment. Persist result even benign/unknown; count outcomes accurately.

## Batch execution

- Local inference: independent inputs, token-length-aware microbatches, bounded CPU/GPU memory; measure throughput.
- Online LLM: trial 10–25 short same-context comments/request with independent opaque IDs and schema; benchmark 1/10/25/50 for quality, tokens and cross-item contamination. Long/critical context separate request. Max input/output/token budget, concurrent requests, timeout, retry and circuit breaker. No global batch across tenants. If result invalid split batch and retry boundedly.
- Asynchronous provider Batch API for historical work if approved and supported; verify current request/file/token quotas, retention, price and completion window. Store provider batch ID, individual custom IDs, checksum, submitted/result timestamps; poll with backoff; reconcile partial/error files and retry missing only. Never place urgent comments behind long batches.
- Scheduler atomically claims jobs, reserves cost, sends request outside DB transaction, validates response, writes result + actual usage + outbox idempotently. Lease fencing, provider call ID, timeout ambiguity tracked for reconciliation; don't assume exactly-once paid API.
- Reuse key = workspace, normalized input/media hash, relevant context hash, comment version, model/prompt/policy/extractor version and task. Preprocessing reusable across identical assets; contextual classification only if equivalent context. Content edit/context change invalidates needed result. Do not reuse across unauthorized tenants. Scan requests select missing/stale results, optional explicit budgeted reanalysis; do not refetch Meta.

## A2 visual safety

A2 consumes media-ready events; bounded work per asset. Combine comment text, post/thread context and visual signals. If only thumbnail available, label partial; record exact sampled frames and timestamps, no claim of exhaustive coverage.

- Image: validated image, OCR Bangla/English (compare OCR engines), vision/moderation signal, contextual model sees image plus extracted text and relevant context. OCR alone insufficient; memes, symbols and implied meaning need vision.
- GIF: decode complete permitted animation with Pillow/FFmpeg, respect disposal/frame durations; all distinct frames for tiny GIF within cap, otherwise initial 8–16 representative frames with scene-change and time coverage; adaptively sample nearby suspicious transitions. Preserve chronological sequence and timing, not isolated-frame averaging. Cached GIF extraction by asset hash and config.
- Video: FFprobe stream/duration/codec/audio presence; sandbox FFmpeg to extract periodic frames + scene changes and full available audio track within authorized quotas. For 15-second sample, ~1 fps plus endpoints (up to ~16 frames) initial; adaptive dense resampling around detected segments; longer video segmented with caps. OCR frames and dedup repeated text; transcribe available audio with timestamped language-aware ASR (compare current supported transcription models); non-speech sounds not guaranteed classified. Combine frames/temporal sequence, OCR, transcript, comment context; timestamp findings. If audio absent/unavailable, decode fails, or sampling partial, record modality coverage explicitly. For text/image models without native video/audio input, use extracted frames/transcript rather than raw MP4. If future native video model benchmarked, adapter may route to it.
- Mixed: A1 and A2 run independently; fusion waits for expected modalities or bounded terminal partial status, avoids double-counting findings. Different occurrences of same GIF/clip may convey different meaning.
- Media tasks: download, validate/hash, derivative generation, OCR/ASR/vision, fusion as idempotent steps. CPU and model pools separate; backpressure when media backlog exceeds cap.

## Cost and throughput illustrations

1M text at 25 per request = 40k HTTP requests; 10 concurrent at 5s mean ~50 comments/s or idealized 5.56h, excluding quotas/latency variance/retries. Provider request limits and tokens/min/day can dominate. 1M mixed example: 880k text-only, 80k images, 30k GIFs ×8=240k frames, 10k videos ×16=160k frames; 480k visual inputs + 2,500 audio minutes at 15s each. Dedup only within permitted scope. Charge actual units per provider; see [costs](13_COSTS_AND_BILLING.md). Never promise a fixed $/1M without measured token/frame distribution and current pricing.

## Evaluation and promotion

Create consented or synthetic representative bilingual corpus with independent annotators, adjudication and frozen test split, no test leakage. Include Bangla/Banglish/mixed/English, sarcasm, political criticism, quoted abuse, coded threats, emoji, OCR text, silent/audio/video/GIF, missing context and adversarial prompt injection. Report per-label and language precision/recall/F1, false positives/negatives, calibration, severe recall, unknown/partial rates, human disagreement, latency and spend. Evaluate batch size and escalation separately; compare model registry candidates on same inputs and label policy. Set quantitative thresholds before launch with reviewers; do not invent validated rates. Shadow/canary before switching; versioned prompts/model/policy, rollback; manual review for high impact, correction and appeal; no automatic action. Record model/data transfer policy and retention approvals.
