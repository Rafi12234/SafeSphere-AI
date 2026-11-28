# 19 — Backend API Contract Registry: Existing and Proposed

**Current source:** FastAPI `backend/app/main.py` and routers. Browser calls Next same-origin `/api/*` rewrite to FastAPI. All existing endpoints below are **implemented**; proposed paths are **not implemented**. OpenAPI is the live schema contract once response models are introduced.

## Existing endpoint inventory

| Method / path | Data purpose | Notes/guards |
|---|---|---|
| `GET /health` | API liveness | Does not guarantee DB/Meta/worker readiness |
| `GET /health/db` | DB connectivity | SQL `SELECT 1`, no worker check |
| `POST /auth/register` | Create `users`+workspace+owner membership | 201; password hashed; sets HttpOnly cookie |
| `POST /auth/login` | Session cookie | 401 on invalid login |
| `POST /auth/logout` | Delete browser session cookie | No full server-side session revocation implemented |
| `GET /auth/me` | User/workspace/role | 401/403 on invalid access |
| `GET /facebook/connect` | OAuth redirect with hashed state | Requires current session, owner/admin |
| `GET /facebook/callback` | Verify state, exchange Meta tokens, discover authorized Pages | Redirect back with outcome; no tokens to frontend |
| `GET /facebook/connection` | Workspace Page summaries | Includes `granted_scopes`, `has_token` not token |
| `POST /facebook/select-page` | Choose `connection_id` | Authorized workspace, owner/admin |
| `DELETE /facebook/connection?connection_id=UUID` | Clear local token, disconnect | **Does not equal deleting all stored data** |
| `POST /facebook/demo-connect` | Fictional Page connection only | Available only if `FACEBOOK_MOCK=true` |
| `GET /posts?limit=24&offset=0` | Cached posts for selected Page | Limit max 50; post `comment_count` currently null |
| `POST /posts/sync` | Meta latest/older published posts | Body `{"mode":"latest"|"older"}` |
| `GET /posts/{post_uuid}/comments?after=cursor` | **Live Meta** Page comments | Max 100 per Graph page, cursor; none persisted by this route |
| `POST /ingestion/jobs` | Queue persistent comments | 202; `{"post_ids":[UUID,...]}`, 1–25; feature flag and migration required |
| `GET /ingestion/jobs?limit=50` | Recent tenant-scoped jobs | 1–100; disabled returns `{"enabled":false,"jobs":[]}` |
| `GET /ingestion/jobs/{job_uuid}` | One tenant-scoped ingestion job | Status and count; 404 cross tenant |
| `GET /ingestion/posts/{post_uuid}/comments?limit=50&after_id=UUID` | Stored, real comments | Limit 1–100, UUID keyset; no chronological sort |
| `POST /scans` | **Simulated** scan only | `{"post_ids":[UUID]}`; creates fictional fixtures |
| `GET /scans` | **Simulated** scan history | Not real AI scans |
| `GET /scans/{scan_id}` | **Simulated** detailed progress/findings | 18-second scripted clock + fictional labels |

**Operational truth:** feature-flagged ingestion can be in code without working live. Never call `/scans` a real AI endpoint until new mode has separately passed acceptance tests.

## Existing JSON example (ingestion status)

```json
{
  "id": "synthetic-uuid",
  "post_id": "synthetic-uuid",
  "status": "pending",
  "pages_fetched": 0,
  "comments_fetched": 0,
  "retry_count": 0,
  "last_error": null,
  "created_at": "2026-11-28T00:00:00+00:00",
  "updated_at": "2026-11-28T00:00:00+00:00",
  "finished_at": null
}
```

These are **example values only**, not actual production job IDs.

## Future API contracts — propose, review, THEN implement

| Proposed path | Caller | Purpose |
|---|---|---|
| `POST /v1/real-scans` | owner/admin/analyst as allowed | Validate post/comment scope and budget; queue actual AI scan |
| `GET /v1/real-scans/{scan_id}` | member/reviewer | Progress/status/coverage/estimated & final cost |
| `GET /v1/real-scans/{id}/findings` | reviewer | Cursor paging, severity/language/label/review status filters |
| `POST /v1/findings/{id}/review` | reviewer | Confirm/dismiss + reason, version concurrency |
| `GET /v1/incidents` / `/{id}` | reviewer | Real incident summary/timeline with source links |
| `POST /v1/incidents/{id}/review` | reviewer | Audited status change |
| `POST /v1/cases` / `GET /v1/cases/{id}` | reviewer | Persist evidence case and access |
| `POST /v1/cases/{id}/evidence` | authorized reviewer | Add validated evidence references/hashes |
| `POST /v1/cases/{id}/report-drafts` | reviewer | Generate new A4 version with citations and cost reservation |
| `GET /v1/reports/{id}/versions/{n}` | authorized member | Preview exact version, source manifest, status |
| `POST /v1/reports/{id}/feedback` | reviewer | New revision proposal, never edit approved bytes |
| `POST /v1/reports/{id}/approve` | owner with step-up | Approve exact hashes, recipients and attachments |
| `POST /v1/deliveries` | trusted approval service | Idempotent external sending, disabled until recipient verified |
| `GET /v1/billing/summary` | owner/billing role | Per-agent direct costs, 30% markup, invoice/estimates |
| `GET /v1/billing/scans/{scan_id}` | authorized member | Agent/model/tool line items and usage |
| `POST /v1/budgets` | owner/admin as allowed | Atomic workspace/scan spend cap |
| `POST /v1/integrations/{channel}/link` | owner | Short-lived account linking |
| `POST /v1/copilot/messages` | authorized user | Grounded A5 answer with source/tool IDs, cost budget |

These **names are placeholders** for contract discussion. Use tested OpenAPI/Pydantic and documented stability policy.

## Standard response envelope for newly designed APIs

```json
{
  "data": {},
  "meta": {
    "request_id": "opaque-correlation-id",
    "workspace_id": "trusted-workspace-id",
    "next_cursor": null,
    "partial": false,
    "coverage": "complete|partial|unknown",
    "updated_at": "ISO-8601"
  },
  "error": null
}
```

Old API responses need not be retrofitted without coordinated consumer migration. New APIs should use uniform status/error codes and never echo credentials. Implement request-model validation and explicit response types.

## Security and pagination contracts

- **401** unauthenticated; **403** forbidden/permission denied; **404** wrong workspace/unknown object (avoid enumeration); **409** state conflict; **422** input validation; **429** throttled; **503** dependency/feature disabled; other 5xx sanitized.
- For writes: require origin+CSRF (existing origin check is not a complete CSRF solution), RBAC, optimistic version and idempotency key for paid/external actions.
- For lists: `limit` capped, opaque signed cursor bound to workspace/filter/sort; no public raw DB IDs if they allow enumeration without authorization.
- Signed object downloads require short TTL and resource authorization at request time.
- Expose job states `pending,running,retry,completed,failed,cancelled` and **partial coverage** distinctly; progress counts must have truthful semantics.
- Do not return full comment text in logs, trace metadata or generic error payloads.
- Authentication and billing must be enforced in FastAPI, not only React/Next navigation middleware.

## Contract-driven development

Backend DRI creates Pydantic request/response model, OpenAPI example and negative tenant test; frontend DRI generates/types client and adds query cache invalidation; both pass CI. Record migration and rollback for response changes. For sensitive tools, prefer server-internal APIs, not public endpoints.
