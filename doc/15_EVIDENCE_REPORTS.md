# 15 — Real Evidence Cases, A4 Reports, Approvals and Safe Submission

**Status:** planned. The original SQL has `evidence_cases`, `evidence_items`, `report_versions`, `notification_events`, `moderation_actions`; `frontend/src/app/reports/page.tsx` currently uses a **hard-coded simulated report and fake PDF export toast**. No actual complaint delivery exists.

## Strict separation of fact, inference and human conclusion

| Content category | Source | Permitted wording |
|---|---|---|
| Captured fact | Authorized Page post/comment and metadata | “This text appeared in the retrieved record at capture time” (subject to source limitations) |
| Model assessment | A1/A2/A3 with version, score and explanation | “The system flagged potential …” |
| Human finding | Reviewer confirms/dismisses with audit | “A reviewer marked this finding confirmed” |
| Policy reference | Approved official Bangladesh source + version and section | “This provision may be relevant; verification required” |
| Legal determination | Appropriate authorized process | SafeSphere **must not** claim court/police finding or guilt |

## Evidence lifecycle

1. Analyst opens a real `evidence_case` from reviewed `incident`; confirms tenant scope and role.
2. Selects source `social_comments`, `social_posts`, optional `comment_media`; snapshots allowed text/source URLs and capture time in `evidence_items`.
3. Preserve provider ID, original timestamps, captured timestamp, author data quality, source status, post permalink if available, media SHA-256 and image/video extraction frame references; do not fake absent evidence.
4. Put permitted binary files in **private encrypted object storage** with immutable-style version IDs; avoid permanent public links.
5. Maintain chain-of-custody *audit trail* for capture, transformation, report inclusion, redaction, access and export. Hash proves unchanged bytes from capture, **not that content is authentic or that a crime occurred**.
6. Reviewer checks conflicting/removed source content, consent/retention and unsupported AI assertions.
7. A4 drafts narrative, table of source evidence and precise approved policy citations. If sources unavailable, mark `unverified` or omit.
8. Save new `report_versions` entry, explicit status, creator, draft body and generated PDF/hash. Never overwrite previously approved version.
9. Owner/reviewer requests edits; create version N+1 with diff and supersession; feedback and resulting changes are audited.
10. Exact package approval after strong authentication; subsequent edit revokes approval.

## Proposed report structure

1. Cover: SafeSphere case ID, workspace, UTC date, `Draft/Reviewed/Approved` status, version and watermark.
2. Scope and source disclosure: Page and selected posts, date window, Meta permission/visibility limitations, incomplete ingestion.
3. Executive **factual** summary; number of retrieved and reviewed comments, not fabricated counts.
4. Chronology of selected posts, comments and review actions.
5. Finding table: provider comment IDs (redact as necessary), capture/publish times, exact snippets, AI label and reviewer disposition.
6. Incident analysis with explicitly qualified repeat identity, contradictory/unknown context and severity.
7. Evidence manifest: internal evidence ID, origin, source URL, capture timestamp, media/report hashes, retention and access notes.
8. Relevant Bangladesh official policy with verified source/version/section/page and date; **no legal verdict**.
9. Limitations, false-positive risk, missing content, data-handling/consent notes.
10. Signoff: reviewer/owner, exact version hash, date, recipient and delivery channel if authorized; appendices/attachments.

## State machines (proposed)

**Case:** `draft -> under_review -> approved -> closed`, `reopened` only with a new auditable event. Existing DB check needs review before new states.

**Report:** `draft -> pending_review -> approved` or `superseded`. Approval must refer to exact PDF/body/attachment manifest content hashes. A comment or attachment change makes a new report version.

**Delivery:** `not_requested -> pending_owner_approval -> approved_for_specific_recipient -> queued -> sending -> sent|failed|cancelled`; `delivered` only if provider confirms delivery; `acknowledged_by_authority` only with independent official confirmation. `sent` is **not acceptance**.

## Strong owner approval gate

Before authorizing external delivery, UI must show:
- Exact **version ID and hash**, full PDF preview, evidence manifest and file count.
- Verified recipient organisation, official intake channel/email (independently confirmed), mailing subject and body.
- Data sensitivity warning and acknowledgment of the submitter's responsibility.
- Authenticated owner identity with step-up verification/recent login; no approval solely from a chat message, replayable link or AI suggestion.
- Explicit action `Approve this exact package for this exact recipient`, signed server-side approval record, non-repudiation audit as feasible.

**Never send automatically** based on model assessment, Telegram text, a generic "yes", or queued report status. A5 never gets a direct send capability.

## Outbound delivery architecture

```text
immutable report version + object SHA256 + attachment manifest
  -> owner step-up auth + exact-recipient confirmation
  -> approval_event (hashes, actor, time, scope)
  -> transactional outbox with idempotency key
  -> privileged email adapter validates approval hasn't changed/expired
  -> provider accepted/rejected receipt + audit
  -> owner dashboard status (sent != delivered != acknowledged)
```

An official authority may not support submissions by application email. M1 must verify eligibility, channel, official recipient, accepted evidence format, privacy and relevant national laws. **If unverified, disable send and support download/manual submission only.**

## Security, retention and privacy

Malware scan uploaded evidence, restrict MIME/size, protect PDF generation against untrusted HTML/URLs, sign short-lived download links, watermark draft, access-log every download, redact unnecessary personal identities, require scoped permissions for sensitive data, encrypt objects, implement deletion/legal-hold rules with legal guidance.

## Acceptance tests

- Real reviewed finding -> evidence case -> correct source text, capture time and hash.
- Repeated generation with same ID doesn't create conflicting versions; a revision creates a new version with traceable diff.
- PDF is downloadable and actually opens; no 'simulated' toast or fabricated facts.
- Source quote and legal citation verifier catches altered/unsupported references.
- Changing PDF, recipient, subject or attachments invalidates approval; no email sent.
- Replayed approval/send job sends at most once per authorized package.
- Cross-tenant case ID, evidence object URL or report export denied.
- Delivery failure never labeled delivered or officially accepted.

See [case/RAG](13_POLICY_RAG.md), [MCP](14_MCP_SERVERS.md), [security](20_SECURITY_PRIVACY.md).
