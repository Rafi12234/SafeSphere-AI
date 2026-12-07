# 05 — Facebook synchronization and provider load

## Current proven boundary

Meta Graph v27.0 is the current configured default; verify supported version before upgrade. Facebook Login for Business uses config_id, Page discovery via me/accounts, encrypted Page tokens and Page selection. Test token scopes observed: pages_show_list, business_management, pages_read_engagement, pages_read_user_content, public_profile. Business Asset User Profile Access test access yielded tester names and scoped IDs; profile link omitted. No promise for ordinary users. Query fields id,message,created_time,from,attachment,permalink_url; filter=stream; limit=100. Actual video_inline source and photo/animated_image_share metadata verified. Full replies/parent references, media variants, webhook fields and all public scope requirements need live tests.

## Historical sync

- POST monitor/sync validates workspace, Page/post, permissions and budget; existing active job reused by unique partial index; 202 returns progress ID. One initial job per post, cursor from provider only, no following arbitrary paging URLs. Reuse existing ingestion_worker.py.
- Claim using SKIP LOCKED lease; call Meta outside SQL transaction; normalize max returned page; commit bulk upserts + checkpoint + outbox + counters together. Requeue for fair scheduling after each page. Limit retries, no loops on repeated cursor, persist explicit partial state. If invalid cursor, restart bounded discovery with dedupe or supported recovery; never assume permanent resume.
- New/changed/deleted/unavailable counts and coverage, approximate reported total from provider. Existing 20,000 page guard is safety bound, not guarantee. User can cancel/pause/resume. Reconnect on auth errors; no blind retries.
- 100k/500k/1M at 100 per page: lower bound 1k/5k/10k requests. At hypothetical 2 req/s: ~8.3/41.7/83.3 minutes before latency, retries and quota; actual may be hours or incomplete. No fixed allowed rate; no bypass by spreading tokens/apps. Do not call Meta for synthetic load tests.

## Incremental path

Subscribe only authorized Pages to applicable feed webhooks; test pages_manage_metadata and exact current Meta requirements on own Page. Use GET verification challenge and POST raw-body HMAC X-Hub-Signature-256, constant-time comparison, TLS, body limits. Store verified event with dedup key (provider ID if available, else canonical stable event fingerprint) before ACK. Resolve Page to authorized tenant connection; do not trust workspace in payload; support multiple independently authorized workspaces without cross-sharing. Queue event, hydrate only necessary missing fields with gateway. Handle add/edit/remove and replies when exposed; apply event ordering where reliable, reconcile ambiguity. Race initial backfill vs live events: subscribe before backfill where possible, record sync generation, drain events and perform overlap/reconciliation. Do not infer deletion merely because comment absent from incomplete page.

## Scheduler and reconciliation

Track post_sync_state: initial, backfilling, current, partial, paused, failed, reconnect_required, archived. Separate active cursor, last success, last observed provider time, coverage. Adaptive reconciliation for active posts (starting 5–15 min), recent (30–60 min), older (hours/days), archive on demand; tune against budgets. These are policy proposals, not platform limits. Use time filters/order only when official endpoint semantics verified; otherwise bounded overlap/window/full reconciliation under budget. Distinguish missing due to permission, deleted, unavailable and unknown. Reconcile counts periodically, not every dashboard visit. User refresh schedules bounded delta work, never unconditional full history; explicit force resync restricted and audited.

## Shared gateway and rate control

All ingestion, reconciliation, Social MCP and enrichment use one provider service boundary; no AI direct Meta calls. Capture sanitized X-App-Usage, X-Business-Use-Case-Usage and other applicable documented headers, error codes, retry-after when supplied. Use global app + Page/business-use-case budgets, adaptive token bucket/cooldown in PostgreSQL first or Redis for multiple workers. Atomic acquire before request; fair scheduling by tenant/Page; prioritize fresh high-risk work over backfill; cap per-job in-flight and per-tenant backlog. Pause/circuit-break on rate limit/auth/provider failure; backoff with jitter, retry budget, dead-letter/manual replay. Distinguish permanent 403/expired credentials from temporary 429/5xx. Metrics calls/page, records/call, usage headroom, lag, failures, retry age. No raw token/URL logs.

## Public launch

Current private prototype can proceed without public verification. Before unrelated Page customers: official Meta Business Login setup, production app mode/eligible business verification and Advanced Access/App Review as applicable, exact HTTPS redirects, approved permission purposes, terms/privacy/data deletion, data-use review and deauthorization, reviewer demo, live test using unrelated eligible Page manager. Never connect personal profile or unauthorized celebrity posts. Verify current official docs at implementation: [Graph API](https://developers.facebook.com/docs/graph-api/), [rate limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/), [Webhooks](https://developers.facebook.com/docs/graph-api/webhooks/), [Platform Terms](https://developers.facebook.com/terms/). External restrictions remain even if our DB scales.
