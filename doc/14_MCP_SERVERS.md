# 14 — Custom MCP Architecture: Social, Safety/Evidence and Policy

**Status:** planned. No custom MCP servers currently deployed. MCP is a **tool interface layer**, not a replacement for REST APIs, internal services, RBAC, data storage or a safe agent orchestrator.

## Logical servers and ownership

| Server | DRI | Purpose | Trust boundary |
|---|---|---|---|
| **Social Media MCP** | M2 | Query authorized Pages/posts/comments, ingestion status, request safe synchronization | Only workspace Page connections; no raw tokens returned |
| **Safety & Evidence MCP** | M4 (+M3) | Query scans/findings/incidents/cases/reports and propose review actions | Strict case/finding RBAC; mutations audited and versioned |
| **Policy RAG MCP** | M4 | Search approved Bangladesh policy corpus and verify exact source references | Public verified corpus, separate from private tenant evidence |

**M1** owns auth/tool gateway, signing, tracing, budgets and endpoint exposure. **M5** owns approval/review UX.

## Proposed tool catalog (15 tools, NOT currently implemented)

| # | Server.tool | Inputs and behavior | Side effects |
|---|---|---|---|
| 01 | `social.list_pages` | workspace auth -> connected Page summaries | none |
| 02 | `social.list_posts` | connection, cursor, limit -> authorized posts | none |
| 03 | `social.list_comments` | post, cursor, limit, filters -> stored comments | none |
| 04 | `social.get_ingestion_job` | job ID -> status/partial coverage | none |
| 05 | `social.request_sync` | authorized post IDs, max budget -> queue safe ingest | queued write; owner/admin |
| 06 | `safety.get_scan_summary` | scan ID -> real counts and coverage | none |
| 07 | `safety.search_findings` | filters/cursor/limit -> reviewable findings | none |
| 08 | `safety.get_incident` | incident ID -> timeline and evidence links | none |
| 09 | `evidence.get_case` | case ID -> evidence metadata/versions | none |
| 10 | `evidence.propose_case_update` | case ID + expected version + suggested change | draft-only mutation, reviewer approval |
| 11 | `evidence.create_report_draft` | case ID + policy citations -> new draft | versioned draft; NO SEND |
| 12 | `evidence.get_report_version` | case/version -> source hashes and preview metadata | none |
| 13 | `policy.search` | query, date, language, jurisdiction -> scored chunks | none |
| 14 | `policy.get_official_source` | source/version/section -> verified exact passage | none |
| 15 | `policy.verify_citations` | claim list + source passages -> supported/uncertain/invalid | none |

**Deliberately absent:** `send_to_police`, `approve_report`, `delete_comment`, `get_private_token`. Final approval and sending must reside outside autonomous MCP agent execution in a trusted authenticated workflow.

## Tool envelope / authorization model

```json
{
  "request_id": "random-opaque-id",
  "workspace_id": "trusted-from-session-not-model",
  "actor_id": "trusted-user-or-worker",
  "actor_role": "reviewer",
  "tool_name": "safety.search_findings",
  "arguments": {"scan_id": "uuid", "limit": 25, "cursor": null},
  "budget_id": "reservation-or-null",
  "reason": "review incident",
  "idempotency_key": "opaque-for-mutating-call"
}
```

This is a **conceptual authenticated gateway envelope**, never supplied verbatim by an untrusted model. The server derives workspace and role from validated identity, checks object ownership, enforces per-tool allowlists and quotas; models may request desired arguments, not dictate authorization.

Tool response includes sanitized object IDs, no tokens, bounded payload, next cursor, data provenance, partial/errors, audit correlation IDs and optional metering reference. Strict JSON schema, length/time/cost caps and server-side allowlist enforcement.

## Tool security

- Use internal network/host binding or authenticated MCP transport; no unauthenticated public tool server.
- Prevent prompt injection: social comments and RAG passages are data-only, untrusted instructions.
- Separate read tools from writes. Use explicit allowlisted mutation endpoints and role checks.
- No arbitrary SQL, shell, HTTP URL fetch, key retrieval, social posting or email send tool exposed to A5.
- Enforce RBAC and `workspace_id` on **every** tool, including indirect IDs nested in report/evidence records.
- Log tool name, request ID, status, actor and cost, not private comment text/credentials.
- Avoid nested tool loops: max call count, tokens/time and dollars per request. Tool failure yields partial outcome.
- Audit business-critical mutations, version conflict, approval/human review and policy source provenance.

## Orchestration paths

- A1/A2 scoring generally do not need MCP (direct worker/code path, cheaper and safer).
- A3 may use `safety.search_findings` and `safety.get_incident` for bounded context; heavy clustering stays deterministic/SQL.
- A4 may call `evidence.get_case`, `policy.search`, `policy.verify_citations` to create a **draft**.
- A5 answers user questions through bounded read-only tools; for modifications, emits a **proposal** that the backend validates and owner accepts.

## Tests and acceptance

- Tool schema contract tests; unreadable/unknown props rejected.
- Tenant A token denied access to B's post, scan, report or cost, including nested/indirect ID combinations.
- Agent prompt injection in comment/policy never triggers unauthorized tools or hidden data.
- Cost caps stop loops, tool timeouts propagate an honest incomplete response.
- No tool can directly submit an external complaint.
- Every tool has DRI, version, documentation, auth matrix and audit event. Disallow deployment if missing.
