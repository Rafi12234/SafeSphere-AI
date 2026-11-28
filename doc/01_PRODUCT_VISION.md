# 01 — Product Vision, Actors, Scope and Success Conditions

## Mission

SafeSphere AI is a Bangladesh-first **AI-assisted social-media safety and evidence workflow**: authorized Facebook Page owners choose posts, the platform retrieves permitted comments, identifies potential harassment (including Bangla/Banglish/English), groups related behavior, helps humans review evidence, prepares source-grounded reports, and optionally routes the **exact owner-approved** package through an authorized submission channel. The long-term platform should serve many independent Pages and workspaces.

This is **not** a surveillance crawler of arbitrary private Facebook accounts; **not** an automatic accusation engine; **not** a legal authority; **not** a self-directed complaint sender; and **not** a claim that all Facebook comments are always retrievable.

## Actors and permissions

| Actor | Allowed target behavior |
|---|---|
| Visitor | Read public landing/terms; no private data. |
| Workspace owner | Own billing, connect/revoke managed Pages, manage members/budgets, approve final submissions. |
| Workspace admin | Manage authorized Page and scans under RBAC; no payment credentials or final delivery without explicit delegation. |
| Analyst/reviewer | See assigned cases, annotate findings, dismiss false positives, prepare versions; access is auditable. |
| Read-only member | View permitted summaries (mask sensitive comment content by default). |
| Background ingestion worker | Read only authorized Page token, fetch bounded batches, store with tenant scope. |
| AI processing worker | Process eligible comments/media under budgets; cannot send external communications. |
| A1–A5 agents | Use scoped, typed tools; propose outputs and cite sources; no unchecked database or outbound authority actions. |
| Telegram/WhatsApp contact | After verified account linking, review notifications and request revisions; final approval requires strong authentication. |
| Platform administrator | Operational diagnostics, never unrestricted tenant-data access by default. |

## Full desired end-to-end journey

1. Sign up; create workspace; confirm identity; configure preferences, budgets, consent and retention.
2. Authenticate with Meta and authorize **only managed Pages**; choose one or multiple Page connections. Early prototype uses the team's own real authorized Page.
3. Select posts; launch **durable** ingestion; workers paginate Page comments/replies; persist provider IDs, text, timestamps, available author identity and provenance; dedupe; checkpoint; reconcile edits/removals.
4. Run a real **Text Safety** pipeline (A1) on stored comments; optional visual path (A2) for permitted images/GIF/video frames; process Bangla/Banglish/English accurately with uncertainty and calibrated labels.
5. Group cross-post findings and flag patterns using only trustworthy stable identities (A3); human reviewer checks false positives and escalations.
6. Open evidence case; preserve source snapshots and integrity metadata; use versioned Bangladesh policy RAG (verified law/policy sources).
7. Draft factual evidence report via A4, with separate evidence, analysis and citations; create versioned PDF and safe evidence bundle.
8. Owner uses dashboard and eventually Telegram/WhatsApp to review/feedback. A5 answers grounded questions and requests revision; A4 regenerates new version. Repeat until explicit approval.
9. Only after owner confirms **exact package, recipient and attachments** may an authorized delivery service send. If official intake does not support this route, user downloads and submits manually.
10. Record acknowledged/failed delivery without implying legal acceptance; keep audit, billing, retention/deletion and appeals.

## Five agents (target, NOT deployed)

- **A1 Text Safety:** contextual multilingual classification; non-harmful speech, uncertainty, explanation and evidence IDs.
- **A2 Visual Safety:** authorized image/GIF/video content, OCR/frame triage, contextual harm and metadata.
- **A3 Incident Analyst:** cross-post clusters, repeat abuse with verified identity, timelines, escalations, conservative severity.
- **A4 Evidence & Report Writer:** source-grounded case summaries, revisions, citations, PDF and attachment manifest.
- **A5 Safety Copilot:** authenticated conversational orchestration, explainability, owner instructions, strict safe tooling.

## Core product principles

- **Truthful presentation:** live Meta comments ≠ AI-reviewed; simulated examples remain marked as demo.
- **Human in the loop:** no automatic legal submission or irreversible actions.
- **Consent and privacy:** minimum necessary Page permissions; mask sensitive text; deletion and retention supported.
- **No automatic identity attribution:** same display name != same account; missing IDs cannot be reconstructed.
- **Scalable, but modest by default:** 100-per-page ingestion, durable queues, bounded workers, keyset page APIs; scale only after evidence.
- **Cost transparency:** each agent's provider charges, infrastructure allocation, 30% service **markup** and payable amount per workspace.
- **Evidence over certainty:** citations, captured timestamps, preserved provenance, confidence calibration and right to dismiss.
- **Bangladesh focus, global-ready:** language and legal-source localization without pretending to give legal advice.

## Boundary of trial vs public release

**Trial target:** all services process the team's own authorized **real Facebook Page** and real Page comments, without depending on unapproved public Meta onboarding. The site's separately fictional demo Page is a different data source.

**Public target:** unrelated Page admins authorize their Pages through an appropriately approved Meta developer app; role-based access, verifications and legal/operational approval are independent external gates.

Success is measured as **real ingestion → real AI finding → reviewed incident → evidence → versioned report → authenticated approval**. No roadmap item is complete merely because a page appears to have the right UI.

## Out of scope without explicit product approval

Scraping Facebook outside permitted APIs, personal-profile timeline access, private messages, non-consensual account surveillance, autonomous accusations, automatic comment deletion or mass messaging, unreviewed official complaint submission, and invented legal precedent. Future Instagram integrations require separate access, permissions and review.
