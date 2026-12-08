# 12 — API contracts and database-first user experience

## Existing routes (inspect actual code before changes)

Backend FastAPI paths; Next.js /api prefix rewrites to BACKEND_INTERNAL_URL. All authenticated nested IDs must be checked server-side. Current OpenAPI/generated frontend types may lag source.

| Method / path | Current behavior |
|---|---|
| GET /health, /health/db | service/DB health |
| POST /auth/register, /auth/login, /auth/logout; GET /auth/me | cookie auth |
| GET /facebook/connect, /facebook/callback, /facebook/connection | OAuth and selected connection |
| POST /facebook/select-page; DELETE /facebook/connection; POST /facebook/demo-connect | selection/revoke/fictional connect |
| GET /posts; POST /posts/sync | stored posts, controlled sync |
| GET /posts/{post_id}/comments?after= | LIVE Meta page, not saved |
| GET /posts/{post_id}/video-stream?ticket= | authorized video CDN proxy |
| POST /ingestion/jobs | 202, {post_ids: [UUID]} max 25, existing active job reuse |
| GET /ingestion/jobs, /ingestion/jobs/{job_id} | job status and processed count |
| GET /ingestion/posts/{post_id}/comments?limit=50&after_id= | DB UUID keyset, max 100, feature gated |
| POST /scans; GET /scans; GET /scans/{scan_id} | fictional simulation only |

Do not silently alter current /posts/.../comments semantics while old consumers exist. Implement new versioned DB-first API, migrate UI, retain live diagnostic route with explicit permission/budget and bounded page.

## Proposed v1 contracts

| Endpoint | Responsibility / permission |
|---|---|
| GET /v1/posts | indexed stored summaries, scoped reader |
| POST /v1/posts/{id}/monitor | enable/pause monitoring, owner/admin; idempotent |
| POST /v1/posts/{id}/sync | enqueue delta or explicit historical mode with budget, 202 job ID |
| GET /v1/posts/{id}/comments | DB keyset, limit 50 default/100 max, filters |
| GET /v1/posts/{id}/statistics | cached/precomputed counts, freshness |
| POST /v1/posts/{id}/analyze | enqueue missing/stale analysis, 202; cost estimate/budget |
| GET /v1/jobs/{id}; GET /v1/jobs/{id}/events | state/progress, bounded polling or SSE |
| GET /v1/media/{id}/access | scoped short signed read |
| GET /v1/findings; GET /v1/incidents/{id} | indexed review data |
| POST /v1/findings/{id}/review | reviewer decision expected_version |
| GET/POST /v1/cases; GET /v1/cases/{id} | scoped case CRUD |
| POST /v1/cases/{id}/reports | generate draft job |
| GET /v1/reports/{id}/versions/{version} | exact draft/approved artifact |
| POST /v1/reports/{id}/approve | step-up, version/hash/recipient/attachments |
| POST /v1/reports/{id}/deliver | disabled unless supported; approval validation |
| POST /v1/copilot/messages | scoped A5 conversation |
| GET /v1/billing/summary | owner/billing role, real meter |
| POST /v1/webhooks/meta, /telegram, /whatsapp | separate provider-authenticated signed inboxes; Meta challenge GET |

Proposed not shipped. Standard errors code/message/retryable/trace ID (no raw provider messages); 401 unauthenticated, 403 forbidden, 404 scoped resource, 409 conflict/stale version, 422 invalid input, 429 quota, 503 disabled/unavailable. Cursor opaque bounded, filter/sort bound, tenant authorized, chronological null strategy. Use response fields items,next_cursor,has_more,coverage,as_of. Request idempotency keys on expensive writes with scoped payload fingerprint; reject same key/different payload. Use OpenAPI generation and contract tests.

## UI plan

- Posts: select/monitor; initial backfill status, stored comments immediately as pages arrive; next/previous or cursor infinite list with virtualization and bounded window. Default DB read, no Meta call on revisit. Show last synced, reported vs unique stored/available, incomplete or stale and quota. Explicit refresh schedules delta, no full fetch. Keep advanced diagnostic live view separately labeled.
- Filters/search backend, severity/language/media/status and legitimate criticism; thumbnails lazy loaded, video user-initiated; masked sensitive content, accessible keyboard/focus, Bangla fonts. No full dataset loaded; progress SSE or bounded polling stops terminal/hidden.
- Dashboard: precomputed totals by source/sync/analysis, queue depth/stale/error, separate media partial status. Never imply all inaccessible comments scanned. Scan creates analysis selection on stored versions, cost confirmation, job progress and real history; demo clearly isolated.
- Findings/cases: reviewer triage, dismiss/confirm/context, evidence and author scope, manual profile link verification, report comparison, PDF download, exact approval preview, receipt status.
- Settings: Page connection/reconnect, monitoring/retention, roles, budgets, notifications, verified links, deletion request. Billing shows actual/estimated provider unit/cost per agent, markup, caps and invoices when implemented.
- Landing: honest capability wording, no fictional metrics promoted as real; public legal links retained. Existing design system/theme/motion can remain; respect reduced motion/mobile accessibility. Replace fixtures only with real API, no hardcoded results.

Acceptance: reopen stored post causes zero Meta calls, 50-row page regardless 1M, refresh does not duplicate, progress survives reload, only authorized media, demo explicitly labeled, errors/retry/partial and empty states truthful.

## SS-009 implemented contract (runtime smoke pending)
GET /ingestion/posts/status?post_ids=UUID&post_ids=UUID (max 25) returns scoped state and latest job, checkpoint/success/error; no raw Graph cursor. GET /ingestion/posts/{id}/comments?limit=50&content_type=all&cursor=... returns newest-first records with NULL dates last, opaque filter/post-bound continuation and has_more. Legacy after_id accepted via scoped anchor lookup; no OFFSET. Media type filter indexed by 0005. Saved reads require active authorized selected Page; disconnected or other Page returns 404. Selecting a real post reads stored records and status, no Graph history request. Explicit Import new selections and confirmed Refresh history queue worker jobs. 50-row page replaced on Next/Previous, max 20 prior cursors, no accumulating million-row list; first page updates on committed checkpoint; active status polls at 3s, terminal polling stops. Advanced live diagnostic is collapsed and one-page-per-action. Media remains temporary provider URLs, not private binary storage. No delta sync or real AI yet.
