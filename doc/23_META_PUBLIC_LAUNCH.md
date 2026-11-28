# 23 — Meta App Review, Current Trial Permission Boundary and Future Public Rollout

## The distinction driving SafeSphere development

The team's **real Facebook Page** is currently accessible through the authorized Meta developer/app-role login: Page discovery, published posts and comments have been observed. This does **not** make the app available to arbitrary unrelated Facebook Page administrators.

A Facebook Page's posts/comments can be visible to people, but programmatic Graph API access requires eligible tokens, granted scopes, permitted use and possibly Meta approval. User consent alone does not waive app-level access restrictions.

## Current working scopes (test configuration)

- `pages_show_list`: identify/manage authorized Page selection.
- `pages_read_engagement`: authorized Page content/engagement reads.
- `pages_read_user_content`: used/required for permitted user-generated Page comment reads as applicable to endpoint/token.
- `public_profile`: base Facebook login identity flow where included.

For any feature, check actual `granted_scopes` from `GET /facebook/connection` and reauthorize after changing the Meta login configuration. Do not expand `business_management` unless a real use case requires it; prior project review explicitly removed that unnecessary request.

## Trial strategy — no unsupported claims

- Keep own authorized Page as a real Meta data source; all five agents can be developed on its posts/comments after ingest.
- The repository's `FACEBOOK_MOCK=true` creates a separate **fictional Page** for UI/demo testing; it is not the real team-owned Page. Keep labels correct.
- Team app-role testers may test within Meta development restrictions where permitted; assigning arbitrary customers as testers is **not** public onboarding.
- Production Vercel URL being public and working on a developer Page is unrelated to general Meta permission approval.

## Future public onboarding sequence

1. M1 confirms data use cases and least-privilege permission matrix including comments/media, and monitors latest Graph API version/relevant docs.
2. Ensure valid privacy/terms/data-deletion pages, authorized contact process, platform deletion responses, security controls, real reviewer account and test Page.
3. Determine eligibility and need for verified Meta Business Portfolio/individual path according to Meta's current workflow. For an unregistered student team this may be a **blocking external requirement**.
4. Complete App Review/Advanced Access for the actual scopes, truthful screen recording and data-processing disclosures.
5. Confirm Meta app mode/roles and permission statuses before inviting outside Page owners.
6. Test with a Page admin **without any app role**, securely and with consent. Validate all key data fields, post/comments pagination and access revocation.
7. Monitor token expiry/reauth, app deauthorization and data deletion requests.
8. Public launch only after security/compliance and privacy review (Bangladesh and any applicable customer jurisdictions).

**No code change bypasses Meta approval**, and verification approval is not guaranteed. Do not promise an unregistered hackathon team an exemption or invent business registration details.

## App reviewer documentation

When applicable, reviewer must be able to:
- access deployed site via direct URL and a working application review account,
- connect an authorized test Facebook Page, select Page/posts, fetch real data,
- see why each permission is needed and where UI displays it,
- see genuine output for comment retrieval and separate labels for fictional AI demonstration,
- confirm no unsupported private-profile access, unsolicited posting/moderation or false data claims.

Never fabricate test credentials, workspaces, business registration information, verified phone numbers or legal identities. Keep actual secrets out of review narrative unless securely requested by Meta via appropriate process.

## Meta API reliability/limits

Page-token usage may be subject to business use case rate limits; track changing headers/error conditions. Current implementation catches some Meta limits and retries, but shared governor is not yet deployed. Retention and deauthorization policies should be validated against Meta Platform Terms. **Publicly visible comments are not unlimited scraping rights.**

Official references:
- [Meta Graph API rate limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/)
- [Page Graph API reference](https://developers.facebook.com/docs/graph-api/reference/page/)
- [Page published posts](https://developers.facebook.com/docs/graph-api/reference/page/published_posts/)
- [Meta developers portal](https://developers.facebook.com/apps/)
- [Existing repository's onboarding details](../docs/FACEBOOK_PUBLIC_ONBOARDING.md)

## Separate third-party approval gates

Telegram generally requires bot setup/security and privacy controls; WhatsApp Business may require business verification, phone number, official API eligibility, opt-in/templates and provider pricing. Official cybercrime complaint channels must be independently verified and might not accept automated reports. Do not combine these into one mythical “all approvals granted” flag.

## Public-release definition of done

- External nonrole Page owner successfully completes authorization with app-approved scopes.
- Appropriate processing disclosures and deletion/retention runbooks are active.
- Cross-tenant data separation and rate budgets proven under test.
- All five agents and report workflow are truthful, versioned and human-reviewed.
- Recipient channels/WhatsApp approvals recorded and separately gated; no inaccurate legal claims.
- Customer support, complaints, billing and incident-response owners assigned.
