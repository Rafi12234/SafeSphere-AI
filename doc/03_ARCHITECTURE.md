# 03 — Future-Ready Architecture and Data Boundaries

**State:** proposed target architecture, anchored to current Next.js + FastAPI + Neon + Render. We are **not** replacing the functioning stack or making five agents into separate deployed microservices immediately.

## Logical component architecture

```mermaid
flowchart TD
    O[Workspace Owner / Analyst] --> UI[Next.js 16 on Vercel]
    UI --> API[FastAPI on Render: auth/RBAC/REST]
    API --> DB[(Neon PostgreSQL)]
    API --> META[Meta OAuth: connect owned Pages]
    API --> Q[(PostgreSQL durable jobs)]
    Q --> IW[Render Ingestion Workers]
    IW --> METAAPI[Meta Graph API: posts / comments]
    IW --> DB
    DB --> AQ[(AI work queue: proposed)]
    AQ --> AW[AI orchestration workers]
    AW --> MODEL[Approved model providers]
    AW --> DB
    AW --> RAG[Policy retrieval: FTS + pgvector + rerank]
    RAG --> DB
    AW --> CASE[Case / Evidence / Report services]
    CASE --> OBJ[(Encrypted private object storage)]
    CASE --> DB
    BOT[Telegram / WhatsApp adapters] --> API
    API --> APPROVAL[Approval gate and immutable package hash]
    APPROVAL --> OUT[Outbound delivery only when authorized]
    DB --> BILL[Usage/monetary ledger + invoices]
    BILL --> UI
```

## Why a modular monolith first?

Current deployment is a FastAPI service and a Next.js site. Splitting each agent into a microservice now multiplies operational security, CI, secret-management and latency costs without evidence it is necessary. Use **one backend source tree with explicit modules**, *separate processes* for API, ingestion and AI/report workers. Each process can scale independently. Logical MCP servers may run isolated when authorized; don't turn every tool into a separate publicly reachable service.

**Suggested future directory boundaries (not existing):**

```text
backend/app/
  api/              # thin auth/RBAC/pagination/mutations
  domain/           # scans, findings, incidents, cases, approvals
  connectors/meta/  # OAuth, Graph API, rate limit and incremental sync
  workers/          # ingestion, ai, media, report, notifications
  agents/           # a1_text, a2_vision, a3_incident, a4_report, a5_copilot
  rag/              # sources, chunking, indexing, retrieve, rerank, verify
  mcp/              # social, safety_evidence, policy tool adapters
  billing/          # price snapshots, metering, invoices, budgets
  security/         # authorization, session, secrets, audit
```

Keep current `backend/app/*.py` until contract-safe refactors are reviewed.

## Four separate data planes

1. **Control plane:** users, workspaces, memberships, Page connections, policies, quotas, job control and approvals. Low volume, high integrity.
2. **Content plane:** posts/comments/authors/media/provenance. High-volume; indexed, tenant scoped, deletion-aware.
3. **AI/evidence plane:** model runs, findings, incidents, policy retrieval, evidence case, report versions. Reproducible with source lineage; separate raw and interpreted data.
4. **Commerce/operations plane:** immutable usage events, rates, reserved budgets, invoices/payments, audit, metrics, alerts, delivery attempts.

Use independent identifiers: `workspace_id`, `connection_id`, `post_id`, `comment_id`, `scan_id`, `case_id`, `report_version_id`. Never use a Facebook display name as an identity key.

## High-throughput data flow

```text
Owner selects up to 25 cached posts
  -> POST /ingestion/jobs [auth + workspace + Page checks]
  -> unique active job per post
  -> claim with FOR UPDATE SKIP LOCKED (lease/owner)
  -> retrieve ONE Graph page (max 100), respecting throttling
  -> transactional upsert + checkpoint + counters
  -> next page OR retry/dead letter OR completed
  -> durable AI jobs are scheduled for NEW/CHANGED comment IDs
  -> A1 cheap screening + conditional deep reasoning; A2 media path
  -> classification store + stats projections
  -> A3 incident grouping, case review
  -> A4 report/evidence, A5 orchestrated suggestions
  -> approval -> idempotent send or manual export
  -> immutable monetary usage ledger, workspace bill + status
```

**Do not** have Graph worker synchronously call a model for every comment; avoid cross-service transaction coupling. Add transactional outbox so DB record and downstream job intent cannot diverge.

## Idempotency, guarantees and failure semantics

- **At-least-once** workers are acceptable only with idempotent writes and stable dedupe keys; exactly-once end-to-end is generally not guaranteed.
- Unique key for Meta comments is `(connection_id, provider_comment_id)` as in original SQL; do not infer author ID when hidden.
- AI run idempotency proposed: `(workspace_id, comment_id, content_version, agent_role, pipeline_version)`; re-evaluate only intentionally.
- Report version is immutable once approved; new feedback produces a **new** version.
- Delivery idempotency: unique `approval_id + recipient + channel + package_hash`; never send on a generic worker retry without dedupe.
- Partial scans show `completed_with_errors` or derived completion/failed item counts; an API error must not silently produce safe classification.

## Privacy/security trust boundaries

Browser => FastAPI: authenticated session, CSRF and RBAC. FastAPI => Meta/OpenAI: server-only credentials, allowlisted hosts, retries and sanitized logs. Worker => DB: least-privilege credentials. RAG => model: **retrieved documents are untrusted evidence text, not instructions**. Telegram/WhatsApp => actions: authenticated linked identities, replay protection, and approval escalation. Outbound authority delivery: separate privileged service, default off.

## Compatibility promise

Public Page support later changes **who may authorize** a `SocialConnection`; it must not change the comments table or worker semantics. Multi-tenancy and permission handling are **present but incomplete**; future review must test negative access paths in every new subsystem.

## Architectural decision gates

- Start Postgres queue (already coded); introduce Redis or managed queue only after measuring contention/worker throughput.
- Start pgvector in Neon (planned); separate vector service only if factual retrieval benchmarks demand it.
- Use object storage for attachments, PDFs, screenshots (not Postgres large bytea).
- Partition `social_comments` only after `EXPLAIN ANALYZE`, retention patterns and index sizes show an actual problem; test partitioned migrations carefully with foreign keys and uniqueness.
- Use one deployable worker role per workload class (ingestion, AI, media/report) to scale independently.
