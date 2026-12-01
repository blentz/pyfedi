# Modern UI: what it needs from the API

For the API completeness workstream (`docs/superpowers/plans/2026-11-07-api-completeness.md`). The modern UI design is
`2026-11-29-modern-ui-design.md`. This file is the contract between the two. The modern UI does not build general API
coverage (MU14). It does build the endpoints marked **ours** below, unless the API workstream would rather own them.

Status: DRAFT, 2026-11-29. Nothing here asks the API workstream to change its order.

## 1. Server-rendered pages: the shared read layer

The modern UI renders pages on the server, so most of its reads go through `app/reads` (W0.1), not through HTTP. It
needs the read layer to stay the one place where feed type, sort, paging, blocks, NSFW and visibility are applied.

| Need | Where | Owner |
|---|---|---|
| Lens filters for the three modes (design §4.1) as composable query clauses: Community (Group posts), Microblog (the `microblogs` community, its per-server views, person-addressed posts, boosts), Tube (primary video or audio media). | `app/reads` | **ours**, added to the read layer. The API workstream reviews them, since the Mastodon and PeerTube APIs could reuse them. |
| A merged community view (design §7.1): posts of several same-named communities, deduplicated across cross-posts. | `app/reads` | **ours**. |
| Keyset or cursor paging stable under inserts, for "Load more" and infinite scroll. | `app/reads` | API workstream, if W1.2 timelines already need it; otherwise ours. |
| A Mastodon-shaped home timeline query (people followed, boosts) for Microblog mode. | `app/reads` | API workstream (W1.2). Microblog mode (P2) uses it. |
| PeerTube kiosk queries (trending, likes, recent, local) for Tube mode. | `app/reads` | API workstream (W2.1). Tube mode (P3) uses them. |

## 2. Client endpoints the modern UI's scripts call

The modern UI's JavaScript calls these for enhancements. Each enhances a form that also works without JavaScript.

| Need | Existing or planned | Owner |
|---|---|---|
| Vote, boost, bookmark, follow, with a response the script can use for optimistic updates. | Existing alpha actions and htmx routes. | No change needed now. |
| Live feed (new posts since a cursor) for each mode's lens. | Existing live feed. | **ours**: extend it to take a lens. |
| Composer: media upload with progress, alt text, content warning, visibility. | Alpha upload and W1.3 media v2. | API workstream. The modern UI uses whichever lands first. |

## 3. Customization endpoints (all new)

Used by the separate customizer application (design §8) and by the plain-form editor. All **ours**, built in modern UI
phases P4 to P6, under `/api/alpha` unless the API workstream prefers another prefix.

| Endpoint | Purpose |
|---|---|
| `GET/PUT /token-sets/{owner}` (draft) | Read and save a draft token set for a domain, community or user. |
| `POST /token-sets/{owner}/publish` | Validate (types, bounds, contrast) and publish. Fails with the failing pairs named. |
| `GET /token-sets/{owner}/versions`, `POST .../rollback` | History and rollback. |
| `POST /token-sets/{owner}/assets` | Upload a banner, avatar or font. |
| `POST /token-sets/{owner}/preview` | A short-lived signed preview URL for a page rendered with the draft. |
| `GET /token-schema` | The token schema with types, bounds and enumerations, so the customizer builds its controls from it. |
| Profile v1 (design §6): pinned posts, fields, featured content, layout, link verification status. | Read and write for the signed-in user. |
| Community appearance (design §7): widgets and order, flair palette, default sort, layout and mode. | Read and write for the community's moderators. |

From the API workstream's OAuth server (W0.2) these need:
- New scopes, for example `appearance:read` and `appearance:write`, limited at check time to owners the person may
  edit: themselves, communities they moderate, domains whose branding they may edit.
- Registration of the customizer as a first-party OAuth app (it may need to skip the consent screen or be pre-approved;
  to be decided with W0.2's owner).
- If the customizer is a browser-only public client (not decided), the IETF's OAuth for Browser-Based Apps draft
  requires the authorization server to support PKCE, exact-match redirect URIs, and refresh tokens that are either
  rotated on every use, with reuse detection and an absolute lifetime that rotation does not extend, or
  sender-constrained (DPoP). Please say whether W0.2 already does or plans to. If the customizer has its own server
  (a confidential client), the existing authorization code flow is enough.

## 4. Things the API workstream should know

- The modern UI changes no existing API response.
- If W1.2 or W2.1 adds lens-like filters of its own (local only, media only), please put them in `app/reads` so the
  modern UI's lenses can share them.
- A token set is never exposed through the Mastodon, PeerTube or Lemmy APIs in v1, and is never federated (MU7).
- Pinned posts and profile fields will federate (MU19) as the actor's `featured` collection and `PropertyValue`
  attachments. The Mastodon API's `/api/v1/accounts/:id` `fields` and `pinned=true` statuses (W1.2) should read the
  same stored data once it exists; until then they can stay empty.
