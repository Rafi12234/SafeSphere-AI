# 16 — Telegram and WhatsApp Owner Review, A5 Copilot and Report Revisions

**Current:** neither Telegram nor WhatsApp integration is implemented. **Sequence:** Telegram pilot with team's own workspace first; WhatsApp Business only after verifying eligibility, provider policies, template and consent requirements.

## User journey (target)

1. Signed-in SafeSphere owner opens Settings -> Linked Channels and initiates **Link Telegram** (or WhatsApp).
2. Server issues short-lived, one-time nonce bound to `workspace_id, user_id, channel, operation`; bot deep link/start event proves ownership of channel identity without trusting a user-supplied chat ID alone.
3. Persist authorized binding (`provider_user_id` scoped to workspace, verification time, opt-in choices and revocation). Avoid exposing chat IDs/tokens in frontend.
4. User opts into specific alerts (new high-severity incident, report draft ready, review reminder) with frequency preferences, quiet hours, language and escalation rules.
5. Real incident -> in-app notification -> optional bot message with **minimal summary and expiring authenticated deep link**, not full sensitive evidence by default.
6. Owner authenticates to dashboard, reviews real findings/evidence/report preview and sends structured feedback (“remove unverified claim”, “include this source”), linked to exact case/version.
7. A5 parses intent as a **proposal**, validates scope and relevant MCP tool permissions, calls A4 to create new `report_versions` draft. Replies with new version and secure review link.
8. Repeat review/revision loop. The final explicit approval of **exact content/recipient/attachments** uses step-up authentication in trusted SafeSphere UI, **not an unverified chat 'approve'**.
9. Delivery service acts only after approval; bot displays sending/delivery status with honest distinction from official acceptance.

## Telegram adapter (proposed)

- Register webhook with secret token; verify webhook header/signature if supported by provider and allowlist origins as feasible; use TLS.
- Map chat/user to verified SafeSphere identity; reject forwarded/replayed links and group chat access by default.
- Support `/start`, `/status`, `/cases`, `/report <case>`, `/help`, `/unlink` or conversational equivalents. All commands derive workspace from verified link, not free text.
- Use idempotent `update_id` / provider message ID, durable inbound queue and finite retries; rate limit; redact logs.
- Compose minimal messages and secure short-lived deep links; handle link expiry, consent revocation and deleted account.

## WhatsApp Business adapter (future)

- Use approved WhatsApp Business Platform provider/Cloud API; separate app/token/phone number approval as required, verify webhook challenge and signatures.
- Confirm valid conversation windows, template categories/pricing, opt-in/out and jurisdiction requirements from live official docs; do not invent policy limits.
- Store template IDs, provider message receipts and messaging cost events; respect STOP/unsubscribe and privacy requests.
- Use a common `MessagingAdapter` interface, not duplicate business logic for two channels; keep owner review state in database.
- WhatsApp availability and billing are **external dependencies** independent of Meta Facebook Page API approval.

## Messaging and Copilot security model

```text
Platform event -> verify signature -> dedupe -> linked actor lookup -> RBAC
 -> classify allowed intent -> read-only MCP context or draft revision proposal
 -> audit + content version -> response in masked form
 -> step-up SafeSphere web authentication for any approval/recipient change
```

Treat all incoming message text and hyperlinks as untrusted. Agent may request bounded tool reads and draft reports but cannot invoke arbitrary network tools, fetch unapproved Page data, expose third-party identity or authorize sending.

### Proposed data records

`message_links`: workspace, user, channel, provider user ID hash/crypted, verified_at, revoked_at, opt_in, preferences. `message_inbox`: event ID, channel, signed status, sanitized payload pointer, processing state/retry. `notification_events` exists but needs accurate provider receipts. `conversation_turns`: actor, workspace, case/report version, content ref, retention TTL and tool audit. Sensitive raw chat retention requires policy.

## Error and abuse cases

- Unknown Telegram user -> no data; start linking flow.
- User sends another workspace's case ID -> 404/forbidden, no information leak.
- Group channel forwards an evidence link -> link requires SafeSphere login and workspace check.
- Bot compromised or webhook secret leaked -> rotate key, suspend channel, revoke bindings, notify.
- WhatsApp out-of-session message -> compliant template or no send; record failed/scheduled status.
- Provider down -> queue retries finite; in-app dashboard remains usable.
- User revokes channel -> stop future notifications and invalidate tokens immediately.

## Acceptance

- Owner links and unlinks a personal Telegram chat securely.
- Bot message about real incident contains no unexpected raw sensitive PII.
- Copilot answer refers only to authorized case and verified source citations.
- Feedback produces a **new** report version, with old one preserved.
- Chat replay/forged webhook cannot alter report or approve/send.
- Changes of case ownership, membership or Page connection revoke chat access consistently.
- WhatsApp-specific acceptance is separately gated by official provider onboarding and tests.

Keep communications separate from irreversible actions. The dashboard is authoritative for what was reviewed and approved.
