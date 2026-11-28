# 09 — Meta OAuth, Page Discovery, Post/Comment Ingestion and Data Quality

**Current trial:** authorized real SafeSphere AI Facebook Page, accessed through the Meta developer/app-role account. **Future:** approved other Page owners; do not hard-code Page ID, credentials or workspace.

## Existing live code, not conjecture

1. `GET /facebook/connect` creates one-time hashed OAuth state in `oauth_states`, redirects to Facebook Login for Business using `FACEBOOK_CONFIG_ID`.
2. `GET /facebook/callback` consumes state, exchanges token, queries `me/accounts`, stores one encrypted Page access token per discovered connection with workspace/connection scope.
3. `POST /facebook/select-page` chooses a connected authorized Page; current selection is saved in `social_connections.capabilities.selected`.
4. `POST /posts/sync` fetches one `/{page_id}/published_posts` page of up to **25** posts and saves `social_posts`; older posts use server-side cursor.
5. `GET /posts/{post_uuid}/comments` uses server-decrypted Page token and `/{provider_post_id}/comments` with `fields=id,message,created_time,from`, `filter=stream`, `limit=100` and optional `after`. Read-only live API, not Neon storage.
6. `POST /ingestion/jobs` enqueues up to **25** selected post UUIDs if `COMMENT_INGESTION_ENABLED`; `ingestion_worker.py` processes **one Graph page per claimed DB job**, upserts in Neon and checkpoints cursor. Requires `0002` migration and background worker.
7. `GET /ingestion/posts/{post_uuid}/comments` returns database-backed **max 100**, default 50, via UUID keyset. This is different from direct Meta viewer.

## Permissions and tokens

Observed current working trial permissions: `pages_show_list`, `pages_read_engagement`, and `pages_read_user_content` (configured for comments). Verify **granted scopes on the current token**, not just desired permissions in a Meta configuration. After changing permissions, reconnect to issue a new authorized token.

Treat Page tokens as sensitive; encrypt at rest, keep key in Render secrets, restrict use to backend workers, log only redacted error/status. Use server-side allowlisted Meta endpoints; never follow Meta-provided `paging.next` URLs blindly or embed a token URL in user-facing logs.

**Personal profiles:** this flow retrieves managed **Page** posts/comments; it is not a personal-profile comments endpoint.

## Ingestion controls (target after current worker)

- **Scope:** validate session, workspace, connection, selected Page status, post ownership and scope at enqueue and before each worker page write. Revocation cancels queued work.
- **Data model:** stable `provider_comment_id` for upsert, nullable `provider_author_id`, optional display name, parent IDs and available timestamps. Never guess absent identity.
- **Pagination:** use returned cursor only; cap cursor size, detect repeats/cycles; maintain last-success state; never assume page size 100 always returned.
- **Rate limits:** read Meta API usage/limit responses where available; per-app and per-Page shared budgets, exponential backoff+jitter, max retries, timeout, circuit breaker and operator DLQ; respect permission errors as nonretryable until reauth.
- **Full backfill vs incremental:** separate historical pagination from ongoing changes. Implement periodic recent-window reconciliation and permitted webhooks as available; handle edited/deleted comments, vanished content and expiry.
- **Coverage:** report `fetched`, `unique stored`, `updated`, `inaccessible`, `failed pages`, `last_synced_at`, `estimated completeness` with uncertainty. “All comments” is never an absolute guarantee under Meta limits.
- **Transactional consistency:** Graph page -> bulk upsert -> checkpoint + outbox in one DB commit; leased worker can replay a page safely. Avoid long Graph calls under DB row lock.
- **Work scheduling:** prioritize small/new jobs fairly, cap simultaneous jobs per Page, prevent starvation of other workspaces.
- **Security:** ensure each auth remains active before processing, no Page permissions expansion without review; no unauthorized Graph requests.

## Failure table

| Event | Worker and UI behavior |
|---|---|
| Meta code 190/102 | mark connection reauth required, pause/cancel dependent jobs, show Reconnect |
| Permission denial 10/200/283 | fail safely with scopes guidance; do not auto-repeat forever |
| Rate limit 4/17/32/613 or 429 | exponential backoff, shared governor and retry budget; preserve cursor |
| Timeout/network 5xx | retry with jitter; same page may replay, dedupe by provider ID |
| DB connection lost before commit | do not advance cursor; retry claim after lease expiry |
| Post/Page disconnected while running | no new ingestion; cancel remaining work after recheck |
| Malformed Meta records | count skipped; persist diagnostics without raw PII; don't invent fields |
| Cursor missing/repeated | mark full collection complete only when reliable; otherwise partial with reason |
| Schema not migrated | ingestion remains flag-off and UI explains activation requirement |

## Test matrix

Own Page with 0, 1, 100, 101, 10k mocked comments; unicode Bangla/Banglish; missing author; same author across posts; exact duplicates; simulated updated/deleted comment; denied scopes; expired token; lease expiry; two concurrent workers; disconnect mid-fetch; cross-workspace post ID; failed Meta page; last-page detection. Real Meta smoke uses authorized team Page only and redacts IDs/tokens in evidence.

## Public API boundary

During the trial unrelated accounts remain restricted by Meta roles/approval. The final architecture is compatible with multiple `social_connections` per workspace; public support needs Meta permission review, verified business portfolio where applicable and a multi-connection scan UX, **not a database replacement**. See [23](23_META_PUBLIC_LAUNCH.md).

Official external references (review live before implementation):
- [Meta Graph API rate limiting](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/)
- [Meta Page API reference](https://developers.facebook.com/docs/graph-api/reference/page/)
- [Meta Page published posts](https://developers.facebook.com/docs/graph-api/reference/page/published_posts/)
