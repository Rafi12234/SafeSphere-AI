# 02 — Current implementation and evidence

Snapshot: 2026-12-08; code baseline `8b9c71ed1a23676fbccd503e94e369f059afefe0` (PR #20). Neon read-only verification during this documentation review. Controlled team Page only. New [unified workflow](18_UNIFIED_BATCH_WORKFLOW.md) is accepted design, not code.

| Feature | Status | Evidence / limitation |
|---|---|---|
| Auth, workspace, revocable session | CODED/TESTED + local login confirmed | #16, #19 fixed legacy-cookie redirect; broader RBAC/step-up and rotation pending |
| Facebook Login for Business, cached posts | VERIFIED limited | Team-authorized Page, encrypted credential, selection, real post retrieval |
| Text/replies, scoped authors, permalinks | VERIFIED limited | filter=stream; parent field opt-in not live verified; no universal ID inference |
| Images/GIF/video | VERIFIED local | #9–11; normalized metadata and ticketed same-origin video; no permanent bytes |
| Neon schema 0001–0009 | VERIFIED | 31 physical tables incl alembic_version; reviewed direct SQL, backups and preserved data |
| Persistent worker and replay | VERIFIED limited + CI | #13; 7 completed jobs at follow-up, no duplicate groups; live crash/recovery not proven |
| Versioning/outbox | VERIFIED limited + CI | #14; 8/8 real rows versioned, 9 versions and 9 outbox rows; dispatcher not implemented |
| DB-first stored timeline | CODED/TESTED + local saved-view use | #15; chronological 50-row pages/filter, no Meta history on read, bounded live diagnostic |
| Security lifecycle | CODED/TESTED | #16; owner-confirmed local purge/refusal of dependent data, cancellation, retention review; no live deletion/restore/rotation/full policy signoff |
| Scoped author metadata | CODED/TESTED | #17; manual unverified URL, opt-in avatar cache default off; app lookup and live permission smoke outstanding |
| Shared Meta gateway | VERIFIED limited + CI | #18; 2 budget buckets, local usage; weighted fairness/load test pending |
| Bounded refresh/scheduler | VERIFIED limited + CI | #20; 4 completed windows at follow-up; earlier snapshot 1 new + 1 changed + 22 unchanged observations, one enabled schedule; automatic due-trigger not independently distinguishable from manual run |
| Unified sequential fetch/AI barrier + one-click UI | PARTIAL | SS-050/051 then SS-017/018; transitional simple preparation UI; engineering controls collapsed, preparation worker remains retrieval-only; analysis boundary implemented but inactive |
| Verified event-driven webhooks | TODO | SS-042; actual remote deletion/order not verified |
| Private permanent media/object playback | TODO | SS-044/045 |
| Outbox dispatcher, real AI A1–A5, MCP/RAG | TODO | Existing outbox only; no real inference |
| Scans/cases/reports | DEMO/PARTIAL | fictional simulated scan; actual reviewed case/report workflow pending |
| Messaging, billing, public launch | TODO/EXTERNAL | no real delivery or ledger; public Meta approval separate |
| 100K–1M scale benchmark | TODO | target only |

## Live database verification (read-only)

Revision 0009_reconciliation; 31 tables, 38 comments (30 demo, 8 real), all 8 real versioned, 9 comment versions, 9 outbox events, 6/6 completed ingestion jobs (3 history, 3 window), 0 duplicate real comment ID groups, 2 shared rate buckets, 1 enabled schedule. Bounded completed jobs show one new, one changed, 22 unchanged observations; total observations are not unique comment counts. Two older historical jobs have unknown coverage and legacy counter breakdown. The database records a schedule enabled; it does not prove a due-triggered run executed. No writes were performed for documentation review. Earlier 37/7 totals are historical checkpoints, not current data.

Applied SQL: 0002–0009 (0001 baseline stamp), backup branch created before reviewed changes; 0004 versions, 0005 filter index, 0006 sessions/lifecycle, 0007 author cache, 0008 gateway, 0009 reconciliation. No pending schema update in this docs PR. Fresh DB uses baseline plus reviewed revisions; production uses guarded direct SQL and recorded version. No credentials in docs.

## Code map

- backend/app/main.py, config.py, db.py; auth.py/security.py server-side revocable sessions; frontend/src/proxy.ts and API client prevent stale-cookie redirect loop.
- facebook.py/facebook_service.py, meta_gateway.py: Page OAuth, selected connection, sanitized Graph transport, app/Page pacing/cooldown; posts.py/posts_service.py cache posts.
- comments.py, video_stream.py: Graph page normalization, expiring media source metadata and authorized CDN video stream.
- ingestion.py: enqueue/status/timeline and per-post schedule; ingestion_worker.py: one page per durable lease, cursor/retry, writes comments and outbox; reconciliation.py: optional scheduled provider-order windows; comment_versions.py: version/hash, parent resolution when supplied, transactional outbox. **No AI barrier yet**.
- authors.py, lifecycle.py: scoped cache/manual URL provenance and owner lifecycle controls.
- models.py: subset ORM; database baseline SQL + migrations authoritative.
- frontend/src/app/posts/page.tsx, PersistentCommentsPanel.tsx, SelectedPostComments.tsx, CommentContent.tsx, AuthorMetadataPanel.tsx: current saved primary viewer and engineering controls; simplified run UI pending.
- scans.py/scan_demo.py: fictional; real analysis must be separate. CI disposable PostgreSQL 16, pytest, frontend unit tests/build. PRs #13–20 merged after passing CI. Verify exact head on new tasks.

## Next

Implement remaining G2 per [roadmap](16_IMPLEMENTATION_PLAN.md) and [unified workflow](18_UNIFIED_BATCH_WORKFLOW.md), starting SS-042 and then storage/dispatcher/batch barrier/simplified preparation UI. Actual Start Analysis requires real AI, cost and privacy gates. No new external activation from this documentation change. Local security/retention/restore, author/parent permissions and scheduled-trigger evidence remain open.

### Follow-up after PR #21
Read-only Neon 0009: 8 real comments, all versioned, 9 versions/outbox, 7 completed jobs (4 windows), no active jobs, 1 enabled schedule, 2 rate buckets. Prior counts are earlier snapshots. SS-051 transitional UI only: normal Posts screen offers Prepare comments or limited Check for updates, plain status and optional saved comments; advanced import/history/window/schedule/author details remain collapsed. Demo scan primary action only for demo Page. No analysis run, barrier, new schema, cost or automatic monitoring activation. Browser smoke pending.

### D13 implementation rebase
D13 rebase, 0010: existing ingestion jobs explicitly execution_kind=preparation (including all existing history/window records). The legacy retrieval path remains only for truthful transitional preparation and diagnostics, not real analysis. Analysis-controlled historical jobs use the same provider/persistence transaction but open a scoped immutable page batch and exact-version membership, create required modality/fusion stage records, and transition to awaiting_analysis. The normal worker claims preparation only; no public analysis enqueue, no production analysis activation, and no model inference. Internal barrier release requires terminal member and stage outcomes, is serialized on job lock and fails closed on authorization loss; repeated release cannot enqueue duplicate pages. Terminal partial/failed outcomes do not count as successful analysis. Scope/FKs/unique open batch and active-post index prevent conflicting preparation; disconnect cancels open batch and purge refuses dependent analysis batches. Future SS-050 still needs actual stage leases/results, context keys/reuse, current-version/stale result and supersession fencing, pause/budget gates, fresh event lane, crash/load tests and real stage dispatcher integration. Synthetic tests use manually injected terminal states, not actual AI.

### SS-042 implementation
SS-042 0011: signed GET challenge and POST callback, bounded body/fanout, raw HMAC validation, minimized per-opted-in-post durable deduplicated inbox, independent tenant scope, explicit local subscription, one leased hydration per post through shared gateway, current-state Graph read and checkpoint fence against active/recent history, transactional version/outbox persistence, disconnect/opt-out cancellation and local purge integration. Removal notification with ambiguous/unavailable read is retained for review, never inferred deleted. No provider subscription performed; HTTPS, pages_manage_metadata/pages_show_list and real feed payload/live permission test pending. Active analysis jobs defer event hydration until SS-050 fresh-lane integration; no real analysis activation. Terminal-event retention/replay UI and authoritative removal ordering remain follow-on verification.

### SS-044 implementation
SS-044 0012: exact current comment-version media occurrence in existing comment_media, scoped content-addressed media_assets, derivative schema, transactional enqueue on persistence and existing-current metadata seed. Dedicated optional python -m app.media_worker, explicit private S3-compatible settings and per-connection retention requirement. CDN HTTPS allowlist, DNS public address pinning/TLS, no redirects, bounded streamed bytes/time, container MIME magic, SHA256 and MD5 upload integrity, conditional immutable upload and verified HEAD, tracked reservations, version/lease/credential fence, scoped dedup, retry/unavailable status, disconnect cancellation. Changed source fingerprint can requeue unavailable current occurrences; no stale version uses newer URL. No external storage provisioned or activated, no real binary transfer, no actual extraction/malware decoder or automatic orphan deletion; privacy purge refuses reserved/ready assets pending coordinated storage deletion, explicit retention/cleanup and provider compatibility checks. Tests use synthetic bytes and mocked S3; SS-045 secure playback next.

### SS-045 implementation
SS-045: bounded page_media lookup for exact current-version occurrence and verified ready asset; saved image/GIF/video use same-origin /media/{id}/content, cookie/workspace/selected Page/current version/retention checks, computed private object key, MIME/size/hash metadata and exact single byte range validation, bounded stream and no public URL. Expired/disabled captured files never silently fall back to Meta; uncaptured records retain labeled transitional provider previews. Synthetic storage and range/tenant tests; actual bucket playback, stored thumbnail derivatives and live browser smoke pending. No schema change.

### SS-046 implementation
SS-046 0013: scoped processing_tasks with exact-version and outbox/batch-stage FKs, unique deterministic envelope keys, transactional metadata-only outbox dispatch+ACK, explicit text/image/GIF/video/fusion pools, SKIP LOCKED claim, lease renewal and owner fencing, bounded retry/dead-letter and stale-version cancellation. Analysis stage envelopes are created atomically with batch membership; preparation events only create route envelopes. Fusion cannot claim until other stages are terminal. No public task mutation endpoint or model calls; stage success requires trusted transactional writer and terminal stage, member outcome/barrier remains SS-050. Optional separate dispatcher is off by default; consumer orchestration, fairness, operator dead-letter replay and production activation pending. Synthetic tests do not represent inference.

### G3 follow-up (2026-12-12)
Code baseline main 37e440ea6121252076eecb440d9a46d2cf1e2b82: #38–40 AI result, usage and text contracts; #41 evaluation seed; #42 gated A1 Responses adapter; #43 exact-version private media input; #44 env-only key readiness and scoped A1 consumer; #46 budgeted synthetic evaluation CLI. All merged PRs passed their applicable CI. No real paid calls, no model approvals seeded, no production migration or external activation by these changes. #45 bounded offline decoder is unmerged while scale is rechecked. Production schema revision not rechecked here. [G3 activation checklist](G3_ACTIVATION.md) explains required keys and gates; unified real Start Analysis, OCR/ASR/vision/fusion, incident/review UI and AI throughput are still incomplete.
