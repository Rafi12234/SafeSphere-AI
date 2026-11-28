# 20 — Security Architecture, Threat Model, Privacy and Release Checklist

**Status:** existing partial protections plus **mandatory unfinished** security controls. Never describe SafeSphere as production-secure merely because it has OAuth, encrypted tokens or a green CI build.

## Assets to protect

Meta App Secret, Page access tokens, stored and generated API keys, Neon credentials, JWT signing keys, Telegram/WhatsApp credentials; user accounts/session cookies, email addresses, Page posts/comments, commenter identifiers and media, sensitive harassment evidence, generated PDF packages, payment/usage records, official recipient configuration.

## Primary attacker scenarios and countermeasures

| Threat | Existing code / gap | Required control |
|---|---|---|
| Cross-workspace record access via UUID | Some routes check `workspace_id`; tenant tests exist in ingestion | Every new query joins/filters tenant + connection/post; deny nested-object IDOR; negative tests across roles |
| CSRF/session misuse | HttpOnly SameSite=Lax cookies; some origin checks exist | Strict CSRF token and same-origin policy for all state changes; OAuth state; session revocation and rotation |
| Compromised Facebook token | Fernet encryption at rest already used | Key custody/rotation plan, token expiry/revocation handling, minimal scopes, restricted workers, sanitized Graph URLs |
| Credential leak through logs | Existing Graph tokens may be included as query parameters to `graph_get` | Redact URL/query at HTTP access logs/tracing, prefer safe authorization header if Meta supports, no request-body secret logging |
| Public registration of unwanted users | Auth creates new workspace; Meta app access limited | Account verification, rate limiting, abuse controls, anti-enumeration, invite/role policies, email confirmation |
| SQL injection / unsafe query | SQLAlchemy ORM used | Bind parameters, allowlisted sorting, no model-generated SQL |
| Prompt injection (comment/media/RAG) | No model integration yet | Treat all content as data, strict tool schemas, no arbitrary URL/cmd, untrusted retrieval, human approval |
| Evidence falsification | Report UI currently mock | Source snapshot/hash, verified provenance, review states, immutable versions, no "verified crime" claims |
| Dangerous automated delivery | Not implemented | Separate privileged send service, explicit exact-hash owner authorization and verified recipient |
| SSRF / malicious media | Media pipeline planned | Allowlist Graph/media hosts, MIME validation, max file bytes, redirect controls, malware scan and egress restrictions |
| Financial runaway | No live cost engine | Atomic budget reservations and spending stop before expensive AI requests; limits on tool loops |
| Report download leak | Signed object retrieval planned | Tenant auth at download, short-lived signed URL, no public bucket, audit, predictable expiry |
| Provider webhook spoofing | Messaging planned | Signature/secret check, replay/dedupe, linked identity and actor RBAC |
| Model logs exposing PII | AI planned | Redact, minimize prompts, provider data controls, limited retention/access, no training claim without verified terms |
| Deployment compromise | CI works | Branch protection, secret scanning, SBOM, dependency pins, least privilege, backups/restore, release approvals |
| DB migration mistake | Alembic baseline manual; mapping partial | Reviewed explicit migration, staging tests, backups, migration revision check, no create_all/autogenerate |
| Insecure owner final approval | Report approval not implemented | Step-up auth, exact report/recipient/attachment fingerprint, replay protection, all changes invalidate approval |

## Current auth realities

`backend/app/security.py` uses HS256 JWT stored as HttpOnly cookie with expiry; `auth.py` handles signup, login, logout and `/me`. This is **basic session auth**, not verified-email/MFA/refresh rotation/security sessions. `frontend/src/proxy.ts` only checks cookie presence for navigational routing; it must not be treated as an authorization engine. `backend/app/main.py` checks nonmatching `Origin` if present on mutations, but **missing Origin is not uniformly rejected there**; some sensitive routes use `_require_origin`. Add server-validated anti-CSRF across all state changes.

## RBAC matrix (target)

| Operation | Owner | Admin | Reviewer | Viewer | Worker |
|---|---|---|---|---|---|
| Connect/revoke Page token | yes | delegated yes | no | no | no |
| Select posts/queue ingestion | yes | yes | optionally assigned | no | per authorized job only |
| Read raw comment text | yes | yes | assigned-case | limited/masked | job-specific |
| Create AI scan | yes | yes | delegated | no | queued only |
| Confirm/dismiss finding | yes | delegated | yes | no | no |
| Create/edit report draft | yes | delegated | yes | no | draft task only |
| Set budgets/invoice method | yes | billing delegate | no | no | no |
| Approve exact external delivery | owner step-up | explicitly delegated and step-up only | no | no | no |
| Send approved report | no direct call | no direct call | no | no | privileged sender checks approval |
| View infrastructure secrets | no by default | no | no | no | narrow operational account only |

Enforce row/object checks **in service methods and SQL**, not only in UI; use database Row Level Security as additional defense if feasible with current connection model, not as substitute for auth.

## Privacy data principles

Purpose limitation (safety review), data minimization, clearly disclosed processing, security by design, least privileges, no unknown third-party PII in demos, user access/export/delete requests, retention policy, third-party vendor inventory, cross-border processing review, AI provider privacy terms and data-processing conditions, breach notification procedure. The fact that a Facebook comment is publicly visible **does not waive** platform API rules or privacy obligations.

**Retention durations are not decided**. Legal/compliance owner M1 must confirm law/provider obligations; implement configurable periods and appropriate holds, not fabricated defaults.

## Essential preproduction security checks

- [ ] Authentication: email verification, password recovery, login rate limit, session invalidation, MFA/step-up for high-risk operations.
- [ ] Authorization: workspace isolation and role matrix on every API, tool and object download; test IDOR and nested IDs.
- [ ] CSRF/CORS: robust server-side protections and trusted origins, no unsafe wildcard credentials.
- [ ] Secrets: scoped per environment, no keys in Git/client/issues/logs; rotation and incident playbook.
- [ ] Web/API input: Pydantic, strict length limits, pagination caps, schema validation, content sanitization, security headers, media scanning, SSRF protection.
- [ ] Models/RAG: prompt-injection tests, spend caps, source citation verifier, uncertainty, refusal/abstention conditions, human signoff.
- [ ] Reports: exact-hash owner approval and outbound default-off; anti-replay, idempotency and event audit.
- [ ] Monitoring: alert on token errors, credential spikes, queue backlog, privacy/tenant breach and AI cost anomalies.
- [ ] Privacy: truthful privacy/terms/deletion pages, deletion/export, vendor inventory and documented data retention.
- [ ] Infrastructure: staging separate from prod, backup restore, zero-downtime migrations, access logging with PII redaction, release protection.
- [ ] Independent review: peer security checklist, threat-model update and end-to-end test evidence per feature.

## Incident handling

Severity levels and containment guidance in [24](24_INCIDENT_RESPONSE.md). On suspected breach, stop outbound sending/inference/ingestion by flags, rotate compromised secrets, revoke tokens and log incident evidence without leaking personal data.

## Decision warning

SafeSphere is a safety/evidence product, not a substitute for law enforcement or legal advice. Release requires current Bangladesh privacy/legal review by qualified people where applicable, and Meta/messaging policy compliance. Do not invent compliance certification.
