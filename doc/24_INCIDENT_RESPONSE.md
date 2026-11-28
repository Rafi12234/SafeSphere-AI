# 24 — Incident Response, Containment, Backup/Restore and Owner Notifications

**Status:** operating procedure to adopt, not a claim SafeSphere has 24/7 monitoring or contracted incident response. M1 is incident commander until a named backup is appointed.

## Severity classification (proposed internal)

| Level | Examples | First action |
|---|---|---|
| **SEV0 Security/abuse** | cross-workspace comment/evidence exposure, leaked Meta/OpenAI/Neon keys, unapproved legal report send, proven PII leak | Immediately stop affected pipeline, revoke keys/sessions, preserve minimal evidence, alert M1 and affected DRI |
| **SEV1 Availability/integrity** | prod DB unavailable, irreversible migration error, all ingestion stalled with data-loss risk, report hash mismatch | Freeze writes/rollout, disable affected feature flag, assess data integrity and backups |
| **SEV2 Degraded** | partial Meta rate limit, stuck AI worker, incomplete job status, billing mismatch without charge | Pause/retry affected queue, alert owner, reconcile costs and mark partial status |
| **SEV3 Minor** | isolated UI broken, docs mismatch, noncritical alert | Create issue, assign DRI, fix in normal review cycle |

Do not promise specific response time or SLA until staffed/resourced. Record incident timestamp in UTC and user-facing locale as needed.

## First ten actions

1. **Detect and triage:** alert/request ID, affected workspaces, symptoms, confidence; no raw PII in public channel.
2. **Stop harm first:** turn off `COMMENT_INGESTION_ENABLED` on worker/API if ingestion leaked; stop AI jobs/billing/sender through planned kill switches; revoke compromised credentials, Page tokens or chat bindings.
3. **Assign commander and scribe:** M1 owns decisions, DRI investigates, one person records timeline and external communications.
4. **Preserve minimal forensics:** redacted logs, deployment SHA, DB migration revision, job IDs, relevant metrics; use secure private incident record.
5. **Scope blast radius:** data classes, time period, affected tenants/providers/exports and whether any external send actually happened.
6. **Contain lateral access:** suspend affected worker, rotate auth keys safely, invalidate sessions, restrict network/IAM, disable public endpoints if necessary.
7. **Assess integrity:** verify DB row counts, unique IDs, cursor/checkpoints, report hashes, invoice events; compare backups.
8. **Recover safely:** rollback flag/code; restore only under approved backup procedure; replay idempotent jobs after checking duplicate/cost behavior.
9. **Communicate appropriately:** follow applicable vendor/legal/regulatory and customer notification duties; don't guess legal deadlines, consult counsel where needed.
10. **Postmortem:** root cause, timeline, detection gap, fixes, test added, owner and due date; redact confidential data.

## Runbooks by failure

### Meta token leak

Disable Meta connector, revoke token in Meta/Facebook (app owner), rotate App Secret if affected, inspect usage, clear/re-encrypt stored credentials if appropriate, force reconnect, verify no unauthorized Pages. Redact all logs that captured token-bearing Graph URL. Reenable only after isolated test.

### DATABASE_URL or Fernet key leak

Rotate database creds with minimal downtime; check query/access logs and replica/network permissions. Fernet key rotation needs controlled decrypt/re-encrypt of existing Page tokens with old key, or deliberate reconnect—not blind replacement.

### Data migration failure

Immediately stop deploying new writers; feature flag off; identify alembic version and physical table/index differences; restore from tested backup or prepare forward corrective migration. **Never execute `DROP` or `alembic downgrade` reflexively**.

### AI cost runaway

Stop AI work/scheduled retries via budget kill switch; list provider request IDs, pending reservations, actual usage; disable premium routing, reconcile provider bill/ledger and notify affected workspace where necessary.

### Wrong AI accusation/report

Quarantine finding/report, prevent delivery, mark AI uncertainty, request human review, withdraw or supersede inaccurate version, preserve correction audit; if sent, follow legal/recipient correction process with evidence. AI output not a legal conclusion.

### Unauthorized official email

Suspend sender and outbox, revoke sending credentials, preserve immutable approval/delivery records, notify authority/customer appropriately after counsel/security review, investigate broken gate and add regression test.

### Webhook/bot compromise

Disable webhook, rotate signing secrets, invalidate links/sessions, inspect duplicate or forged events and outbox; suspend high-risk chat actions until review.

## Monitoring triggers

Rate of Meta 401/403/429, queue age/lease expiry, worker heartbeats, DB connection exhaustion/lag, cross-tenant 403/404 anomalies, uncontrolled model spend, report approval hash mismatch, unexpected delivery attempts, backup failures, stale legal sources. See [29 Operations](29_OPERATIONS.md).

## Required incident record

```md
Incident ID / severity / commander / opened at:
Affected systems, workspaces and data classes:
Detection source, timeline, confirmed vs suspected impact:
Feature flags changed, tokens/keys revoked:
Preserved sanitized forensic references:
Customer/provider/legal communications (reviewed):
Recovery steps, DB revision, deployment SHA:
Verification tests and rollback outcome:
Root cause, prevent recurrence tasks, review signoff:
```

## Business continuity

Propose and later **measure** RPO/RTO per service and data class: Postgres backup restore, encrypted token reauthorization, idempotent job replay, object store file restore and alternate manual report export. A queued Facebook page cursor may expire after long outage; partial historical coverage must be disclosed instead of silently marked complete.

All real incidents must be accessible to authorized responders only; public postmortems must protect private comments and victim identities.
