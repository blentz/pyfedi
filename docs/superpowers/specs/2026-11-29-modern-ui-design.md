# Modern UI: modes, design tokens and customization

Status: DRAFT. Owner rulings MU1-MU21 given 2026-11-29, MU22-MU28 on 2026-11-30 (§2). Open questions in §13. P0 (foundations), P1 (the shell and Community mode), P2 (Microblog mode), P3 (Tube mode), P4 (profile customization), P5 (community theming), P6 (customizer support) and P7 (merged views and remote themes) are built on `feat/modern-ui`; see each plan's "As built" section.

Date: 2026-11-29. Builds on custom themes (`2026-11-18-custom-themes-design.md`), theme code
(`2026-11-18-theme-code-import-export-design.md`), RBAC (`2026-11-03-rbac-design.md`), the microblog views
(`2026-10-08-microblog-instance-views-design.md`, `2026-11-21-microblog-feed-setting-design.md`), the live feed
(`2026-10-07-microblog-live-feed-design.md`) and the shared read layer (`app/reads`, API completeness W0.1). API needs
are listed separately in `2026-11-29-modern-ui-api-dependencies.md`.

**Terms.**
- *Classic UI*: today's templates, Bootstrap-based, with the shipped and custom themes. Unchanged by this design.
- *Modern UI*: the new template tree, stylesheet and scripts this design adds.
- *Mode*: one of **Community**, **Microblog**, **Tube**. A mode is a *lens* (which content is shown) plus a *skin*
  (how it is laid out). Every mode reads the same stored ActivityPub content.
- *Design tokens*: named, typed values (colors, type, shape, density, imagery, layout choices) that the modern UI's
  CSS reads as custom properties. A *token set* is a validated JSON document of them.
- *Theme layer*: one source of token sets, in a fixed precedence order (§5.3).
- *Customizer*: the WYSIWYG editor for token sets. A separate application, not part of this repository (MU6).

## 1. Intent

Three problems:

1. **Early reviewers consistently say the site looks dated.** The classic UI is a good forum UI with little dynamism.
2. **Microblog content is hard to find and hard to understand.** Every microblog post without a community of its own is
   stored in the local `microblogs` community, so a Mastodon-style timeline reaches users as Communities > Microblogs.
   Users who came for people, not topics, have to learn a forum's model first.
3. **Video and podcast content has no home of its own.** PeerTube videos and Castopod episodes appear as forum posts
   with a link or an embed.

The modern UI shows the same content three ways. Community mode is the PieFed/Lemmy experience, modernized. Microblog
mode looks and feels like Mastodon or Twitter: people, timelines, threads. Tube mode looks and feels like
PeerTube or YouTube: a video grid, a watch page, channels and podcasts. Users switch modes at any time. Profiles and
local communities can be customized with design tokens, which a WYSIWYG customizer edits.

The modern UI is opt-in. Each domain's admins choose its default UI (MU10, MU15).

## 2. Owner rulings (2026-11-29, 2026-11-30)

| # | Ruling |
|---|---|
| MU1 | **Server-rendered with progressive enhancement.** Jinja, htmx and small web components. Every page works without JavaScript. No single-page app. |
| MU2 | **A mode is a re-skin plus a lens and filter over the same ActivityPub content.** No mode stores content of its own, and no migration moves content between modes. |
| MU3 | **Microblog mode looks and feels like Mastodon/Twitter, Community mode is today's PieFed/Lemmy UX, Tube mode is a PeerTube/YouTube skin** for video and podcast (Castopod) content. |
| MU4 | **Design tokens only** for profile and community customization. No raw CSS or JavaScript from users or moderators. Raw CSS and theme code stay with domain theme holders, in the classic UI. |
| MU5 | **The viewer's own settings always win** over any domain, community or profile theme: reduced motion, contrast, font size, color scheme, and turning custom themes off. |
| MU6 | **The customizer is a separate application**, outside this repository. It edits token sets through the API. This repository owns storage, validation, preview and publishing. |
| MU7 | **Profile customization v1**: banner and avatar, pinned posts, profile fields, a choice of layout, a featured content section, and link verification. All of it in v1, none of it federated. |
| MU8 | **Community theming**: moderators of local communities control tokens, banner and header, sidebar widgets and their order, the flair palette, default sort, default layout and default mode. |
| MU9 | **Remote communities are not themed locally.** They take the domain theme, then the user's. An admin setting allows using a remote community's own theme where one is available. |
| MU10 | **Opt-in, classic UI is the default.** Each domain's admins choose that domain's default UI. |
| MU11 | **Classic themes stay with the classic UI.** Shipped themes, custom themes and theme code keep working there and do not apply to the modern UI. (Their stylesheets still do not; each theme reaches the modern UI through a token set counterpart: `2026-12-05-custom-theme-tokens-design.md`, CM1-CM4.) |
| MU12 | **Customizer workflow**: live preview, drafts, publish, version history and rollback, an accessibility check before publishing, and entries in the moderation log. The customizer is itself fully accessible. |
| MU13 | **Accessibility target**: WCAG 2.2 AA everywhere, AAA where feasible. Captions policy for Tube, a documented keyboard model, screen reader testing, axe in CI, visual regression tests. |
| MU14 | **API completeness is the other workstream's.** This design lists what it needs from the API (`2026-11-29-modern-ui-api-dependencies.md`) and does not build general API coverage. |
| MU15 | **No separate entitlement.** Who may use the site at all is decided elsewhere (registration policy); every signed-in user may choose either UI. There is no `use modern ui` permission. (Supersedes the premium wording of MU10, Q14, Q15.) |
| MU16 | **Logged-out visitors get the domain's default UI with no customization**: domain defaults only, no community, profile or user theme (§5.3; see Q17 on how this differs from the classic UI today). |
| MU17 | **Merged community view** is the plain community names feature: `/c/<name>` shows every same-named community as one view (§7.1). Fixed 2026-11-29 on its own branch (`feat/merged-community-view`); Join joins every member. |
| MU18 | **Remote community themes are used where available**, behind the admin setting of MU9. Today's source is PieFed's federated `theme` (a shipped theme's name); a shipped theme therefore needs a token set counterpart (§7.2). In a merged view, a setting picks which member community's theme is shown. |
| MU19 | **Pinned posts and profile fields federate** (`featured`, `attachment` `PropertyValue`), because it is cheap and Mastodon shows them. The rest of profile customization stays local. (Amends MU7.) |
| MU20 | **Unported pages render in a compatibility shell** inside modern chrome (§3.2, option a). |
| MU21 | **Visual direction must compete with the incumbents** and make community discussion and microblog conversation feel more personal. UX research proposes options for the owner to choose from (`2026-11-29-modern-ui-ux-ideas.md`). |
| MU22 | **The mockups are the visual direction** (2026-11-30, `2026-11-29-modern-ui-ux-ideas.md` §5.1). Base: soft social app. Long-form and Community typography: warm editorial. Profile and community front doors: expressive. Tube: dark first. One token set throughout. Resolves MU21. |
| MU23 | **Showing scores in Community mode is an admin setting**, per domain: show them, or hide them until the viewer votes. The default shows them, as the classic UI does. |
| MU24 | **The mode switch is a pill**: in the left rail on desktop and under the header on a phone. |
| MU25 | **Lounge is a future feature**, out of P0-P7: a live chat per community that fits ActivityPub. Candidates are XMPP and IRCv3; the options need research first. |
| MU26 | **The community "regulars" strip ranks by karma** this month, not by reciprocity. (Overrides idea 13's ranking.) |
| MU27 | **The customizer uses stack A:** Flask as a backend for the frontend, with Jinja, htmx, Spectrum Web Components and a few ES modules. Login tokens stay on its server. |
| MU28 | **Logged-out visitors see community and profile themes, as in the classic UI.** Amends MU16: they get the domain default UI with layers 1-3 of §5.3, but no user theme. Resolves Q17. |

## 3. Architecture

### 3.1 Choosing the UI for a request

The UI is resolved once per request, before rendering:

1. Requested by the viewer for this request (a "view in classic" link).
2. The signed-in viewer's own choice (MU15).
3. The domain's default UI (MU10). Logged-out visitors always get this one (MU16).
4. Classic.

Federation, API and feed (RSS) responses are never affected.

### 3.2 Templates

The modern UI is its own template tree, `app/templates/ui/modern/`, with its own `base.html`. `render_template`
already checks `themes/<theme>/<name>` before `<name>`. It gains one step before that: under the modern UI it checks
`ui/modern/<name>` first, and classic theme overrides are skipped (MU11).

**Pages not yet ported (MU20).** The modern UI is built page by page. A page with no modern template renders in a
compatibility shell: under the modern UI, a classic template's `{% extends "base.html" %}` resolves to a modern shell
that supplies the classic blocks (`app_content`, `scripts` and the rest) inside modern chrome, with the classic
stylesheet scoped to the content area. The most-visited pages are ported first (§12).

### 3.3 CSS

- **No Bootstrap.** The modern stylesheet is written against design tokens as CSS custom properties.
- **Cascade layers set precedence**, in this order:
  `@layer reset, tokens.default, tokens.domain, tokens.context, base, components, utilities, viewer;`
  `tokens.context` holds the community or profile token set of the current page. `viewer` holds the viewer's own
  settings and is last, so MU5 holds by construction and not by specificity.
- **Respects user media queries:** `prefers-reduced-motion`, `prefers-contrast`, `prefers-color-scheme` and
  `forced-colors`. Every token set has a light and a dark variant.
- **No build step required** to serve it, matching the classic UI. Native CSS nesting and layers are fine for the
  browsers in the support matrix (Q2).

### 3.4 JavaScript

- ES modules and small custom elements (`<pf-player>`, `<pf-mode-switch>`, `<pf-composer>` and so on), each
  enhancing server-rendered HTML that already works without it.
- htmx for partial updates, as in the classic UI. `hx-boost` navigation only where focus and page-title
  announcements are handled (§9).
- Budget: initial JavaScript at most 60 KB compressed per page (Q2). Each module is tested to the repository's 100%
  JS coverage floor.

## 4. Modes

### 4.1 Lenses

A mode's lens is a filter over posts, built on the shared read layer (`app/reads`) so the pages and the API agree.

| Mode | Shows | Hides |
|---|---|---|
| Community | Posts in Group communities, local and remote. | Posts in the `microblogs` community, unless the viewer opts to see them. |
| Microblog | Posts in the `microblogs` community and its per-server views, posts addressed to people rather than to a Group, and boosts of them. | Posts in Group communities, except those boosted by people the viewer follows (Q3). |
| Tube | Posts whose primary media is video or audio: uploaded video, video URLs and video hosting sites, PeerTube `Video` objects, Castopod podcast episodes. | Posts without primary video or audio. |

A post can belong to more than one lens: a video posted to a Group community is in both Community and Tube.

Each post also has a *home mode* from its origin: a `Note` is Microblog, a `Video` or podcast episode is Tube, and a
`Page` or `Article` in a Group is Community. The home mode decides how a permalink opens when the viewer's current
mode does not include that post (§4.3).

### 4.2 Skins

**Community.** Today's information architecture: communities, sorts, threaded comments, voting, flair. Modernized
visual design, density options, card and list layouts.

**Microblog.** The `microblogs` community disappears as a concept in this mode:
- **Home timeline:** people the viewer follows, in time order. Plus **Local** (this domain's people) and
  **Federated** tabs, including the per-server views.
- **Profiles:** Twitter-style, with banner, avatar, bio, fields, pinned posts, featured content and a choice of
  layout (§6).
- **Threads:** shown as a conversation, with the focused post and its ancestors above and replies below.
- **Composer:** a short-form box with a character count, content warning, visibility and media.
- **Actions:** boost, quote where supported, favourite (a vote), bookmark. Follow people, not communities.
- **Live (added 2026-12-01):** each timeline offers members a Live link (`?live=1`); P2 shipped without one. It is
  classic Live reused whole, not a second mechanism: Following is the home page's Subscribed Live
  (`main.home_live_posts`), This server and Federated are the microblogs community's (`community.live_posts_fragment`),
  with their availability rules (`home_live_available`, `live_available`, plus the community page's refusal of a
  private community's outsiders), cursor, SSE feed keys and `live_feed.js`. The timeline's list keeps its id and is
  marked `data-live-feed`, its entries are the items (`data-live-item`), and the fragment routes take
  `?timeline=<tab>`: from a modern page (the `X-PF-UI` header) of a modern viewer they answer with the tab's own
  entries, the posts they found passed through the tab's query (`app.reads.timeline.live`), so nothing the page hides
  arrives live. Any other request gets the classic fragment. Boosts appear on the next load (owner ruling,
  2026-12-01). **Replies arrive live on Following** (the one tab that shows them; same ruling): its fragment is its
  own answer on the same route, `app.timeline_live.following_fragment` over `app.reads.timeline.live_following`, the
  page's own post and reply queries (so the viewer's own notes arrive too), each row also passing `readable`. Its
  cursor is `<post id>.<reply id>`, the newest of each the viewer was shown; it starts at the newest the page lists
  and moves only past rows the viewer may see, so it tells nothing of any other, and anything else is a 400. A reply
  is listed only when its root and its parent are ones the viewer may see (the page applies the parent rule too).
  Following's SSE feed is `microblog`, woken by a microblog post (`live_feed_keys`) and, after the commit, by a public
  reply in a microblogs community (`app.community.live`, an after-flush/after-commit listener as the Mastodon
  streaming events use; an empty payload).
  The microblogs community's own page (and a server view's), which lists its posts as notes, takes its Live the same
  way: its list is the live one and its fragment is asked for `?timeline=federated` (fixed 2026-12-01: the notes list
  had shown the Live chip over a list nothing fed).
- **Announcing held posts (added 2026-12-01):** in every Live view, classic and modern, the "New posts: N" pill is
  a plain button and the count is said through a separate visually hidden `role="status"` element (`#live_announce`),
  by `live_feed.js`: only when the count changes, at once and then at most every 15 s (the latest count at the end of
  a quiet spell), and emptied silently when the posts go in (§9, "Live content").

**Tube.**
- **Home:** a video grid with Trending, Recent, Subscriptions and Local, mirroring the PeerTube kiosks of the API (W2.1).
- **Watch page:** player, title, channel, description, chapters, captions and transcript, and comments.
- **Channels:** users and communities that post video. **Podcasts:** shows and episodes, with an audio player.
- **Mini-player:** a persistent mini-player that keeps playing across navigation (Q4: it needs boosted navigation and
  must stay accessible).

### 4.3 URLs and switching

- Canonical object URLs (`/post/<id>`, `/u/<name>`, `/c/<name>`) are unchanged. They are federation identifiers and
  links in the wild, and they work in every mode and in the classic UI.
- Mode-specific surfaces get mode-prefixed paths, for example `/home` (Community), `/timeline` (Microblog) and `/tube`.
  These are shareable, and Back works.
- A canonical object URL renders in the viewer's current mode if the object is in that mode's lens, otherwise in its
  home mode, with a one-click switch (Q5).
- The mode switch is in the header, as a labelled navigation landmark with a keyboard shortcut. Each viewer's last
  mode is remembered. Each domain and each local community has a default mode (MU8).

## 5. Design tokens

### 5.1 Schema

A token set is JSON in the W3C Design Tokens Community Group format (first stable version 2025.10: Format and Color
modules, with the Resolver module for light and dark), so sets can be exported to and imported from design tools.
The schema is published as JSON Schema with a version. It has these groups; each value is typed and bounded:

| Group | Tokens |
|---|---|
| color | Semantic roles (surface, surface-raised, text, text-muted, accent, accent-text, link, border, control-border, focus, danger, success, flair-1 to flair-8), each with light and dark values. `border` is decorative and unchecked; `control-border`, a form control's boundary, is held to 3:1. A set that sets any colour sets every role, so its contrast is checked whole. |
| type | Body and heading families, each from an allowlist plus fonts uploaded to this site; a scale step; line height within bounds. |
| shape | Corner radius (none, small, medium, large, pill); border weight. |
| density | Compact, comfortable, spacious. |
| imagery | Banner (uploaded image, focal point, alt text); avatar shape; header style (enumerated). |
| layout | Enumerated choices that depend on context: a profile's layout (§6), a community's default layout and sidebar widgets (§7). |
| motion | Only reduces: an author can turn decorative motion off, never on against the viewer. |

There is no free-form CSS, no `url()` except to assets uploaded to this site and served from it, and no selectors.
Token values become custom properties in one generated, escaped `:root`-scoped (or page-scoped) block.

### 5.2 Validation

The server validates every token set on save and on publish; it never relies on the customizer to do so.
- Types and bounds for every token.
- **Contrast:** every text/background pair meets WCAG AA (4.5:1 text, 3:1 large text and UI components, 3:1 focus
  indicator) in both light and dark. Publishing fails, with the failing pairs named; saving a draft does not.
  The WCAG 2.x relative-luminance ratio is computed with `coloraide` (MIT), and the published schema documents the
  algorithm and rounding so a client's check gives the same answer at the thresholds. APCA is not used: it is not
  part of WCAG, and its reference implementation's licence restricts commercial use.
- Banner alt text is required, or the banner is marked decorative.
- Assets: image and font types and sizes as for custom themes, scanned and re-encoded like other uploads.

### 5.3 Precedence

From lowest to highest:
1. Modern UI defaults.
2. The domain's token set.
3. **Context:** on a local community's pages its token set (MU8); on a profile, that profile's (MU7). On a remote
   community's pages, nothing, unless the admin setting allows its remote theme (MU9, MU18, §7.2). In a merged view,
   the theme its setting picks (§7.1).
4. The viewer's own token set (a user theme), if they have one.
5. The viewer's settings (MU5). These cannot be overridden.

The viewer can turn context themes off (the existing `allow_community_themes`, extended to profiles), in which case
layer 3 is skipped. Logged-out visitors get layers 1 to 3 (MU16, MU28): the context theme, as the classic UI shows it, but no user theme.

### 5.4 Storage

A token set row has an owner (domain, community or user), a draft and a published version, and a version history
that keeps the last N published versions for rollback. Uploaded assets belong to the owner and are removed with it.
Publishing, rollback and deletion of a community's token set are entered in the moderation log.

## 6. Profile customization (MU7)

Pinned posts and profile fields federate (MU19); the rest is local only in v1. Remote profiles render with defaults
plus what ActivityPub gives (avatar, banner, bio, fields, featured posts).
- **Banner and avatar**, with a focal point for each and an avatar shape.
- **Pinned posts**: up to a fixed number (Q7), in an order the owner chooses.
- **Profile fields**: label and value pairs, up to a fixed number, Markdown links allowed.
- **Layout**: Feed, Grid (media first) or Media wall. Viewers can override the layout for themselves.
- **Featured content**: a curated section of posts, communities, feeds and links, with headings.
- **Link verification**: a link in a field is verified when the linked page has `rel="me"` pointing back at the
  profile. Fetching uses the existing outbound safeguards (no private addresses, timeouts, size limit), is rate
  limited, and is repeated periodically and when the field changes.

Federation (MU19): pinned posts are the actor's `featured` collection (an `OrderedCollection` of the pinned Notes)
and fields are `attachment` entries of type `PropertyValue`, as Mastodon sends them. Changes go out as an `Update`
of the actor. A remote actor's `featured` and `PropertyValue` fields are ingested and shown on their profile. A
verified link is shown as verified only when this site verified it, never on the remote site's word.

## 7. Community theming (MU8, MU9)

For local communities only. Holders: the community's moderators (owner and mods). Q9 asks whether a narrower role
is wanted.
- Token set (§5) for the community's pages.
- Banner and header style.
- Sidebar widgets from a fixed catalogue (about, rules, moderators, related communities, flair legend, links, live
  posts, upcoming events), with their order.
- Flair palette: the flair color tokens, contrast-checked against flair text.
- Default sort, default layout (card, list, compact, gallery), default mode (MU8).

Remote communities: no local overrides (MU9).

### 7.1 Merged community view (MU17)

The merged view is the plain community names feature (`2026-11-19-plain-community-names-design.md`,
`app/plain_names.py`): with instance details off, a community is shown by its bare name and `/c/<name>` is "the"
community of that name. The owner's intent is that `/c/<name>` is the merged view of every same-named community.
As built (checked 2026-11-29), it is not:
- `/c/<name>` resolves to **one** community, either the local one or the top-ranked one (joined, then most subscribed
  here), and shows only that community's posts (`activitypub/routes.py` `community_profile` → `show_community`).
  The same-named communities that lose the ranking are not shown at all. The spec's trade-offs section accepts that
  they "can't be reached by a bare link".
- A local community of that name always wins, so remote same-named communities never join it.
- The menus and `/communities` list each name once (`name_key`, `_duplicate_groups`, `plain_list_clause`), which
  already defines the groups a merged view needs.

The fix (branch `feat/merged-community-view`, 2026-11-29; the plain names spec has the details):
- **Members:** communities whose URL name matches (`name_key`; titles are not used, as anyone can copy one), up to
  20, each one the reader could open on its own page (`_mergeable`: not banned, hidden, blocked, private to others,
  or refused by the NSFW/NSFL gates).
- **Posts and comments:** the members' together. A cross-post (`Post.cross_posts`) is listed once, as its oldest
  live copy.
- **Representative:** the community `_resolve` ranks first stays the representative. It supplies the header,
  sidebar, rules and moderators, and the sidebar lists the other members by handle.
- **Actions:** Join joins every member (`/community/<name>/join_all`); leaving stays per community. Posting goes
  to the representative, as before. The modern UI may add a "post to which?" chooser. Action URLs keep naming
  exact communities.
- **Not merged:** the microblogs community (its server views already split it by server), handles
  (`/c/name@host`), and readers with instance details on.
- **Theme:** the context theme (§5.3, layer 3) comes from the admin setting below; the default is the representative's
  (today's `theme_community`).

A merged view's theme setting picks the context theme: the representative's, a named member's (local or, where
allowed, remote), or none.

A merged view's theme setting picks the context theme (§5.3, layer 3): a named member community's theme (local or,
where allowed, remote), or none.

### 7.2 Remote community themes (MU18)

The only community theme that federates today is PieFed's: a Group's `theme` property, the name of one of the
shipped classic themes (`received_theme`, custom themes spec §3.9). It names a classic stylesheet, which the modern UI
does not use (MU11). So:
- Each shipped classic theme gets a token set counterpart, shipped with the modern UI, derived from the theme's palette
  and type. A remote community whose `theme` is a shipped theme takes that token set when the admin setting allows
  remote themes.
- An unknown or missing `theme` gives no context theme.
- Later, an ActivityPub extension carrying a token set (for sites running this UI) can be added. Not in v1.

## 8. Customizer (MU6, MU12)

A separate application that is a client of this site's API. This repository provides:
- Storage, versions, validation and publishing (§5).
- **Preview:** an endpoint that renders a real page (a profile, a community, a post) with a *draft* token set applied,
  signed for one draft and short-lived. The customizer frames it, so the preview response allows only the customizer's
  configured origin in `frame-ancestors`; only preview responses relax framing. Preview responses carry
  `Referrer-Policy: no-referrer` and `X-Robots-Tag: noindex`, and act as nobody (no session cookie is used or set).
- **Preview bridge:** a small script loaded only on a valid preview. Over `postMessage`, with the customizer's origin
  checked exactly in both directions, it:
  - receives token patches and rewrites the custom properties live, without a reload, through the same generator
    as published CSS, so the preview matches the published result;
  - draws hover and selection outlines and, on click, reports the element's token roles. Modern templates mark
    themable elements with `data-token-role` attributes;
  - lists the selectable elements, so the inspector has a keyboard alternative to clicking;
  - runs axe-core (MPL-2.0, used unmodified) in the page and reports the results for the pre-publish check.
- OAuth scopes for reading and writing token sets, limited to what the signed-in person may edit.
- A configured customizer URL (an admin setting): where "Customize" links go, and the only origin the preview may be
  framed by. Unset, the links are hidden and only the plain-form editor is offered.
- A plain-form token editor in the modern UI's settings pages, for people without JavaScript and as a fallback.
  It edits the same token sets (Q10).

The customizer's own requirements (MU12): live preview, a click-to-select inspector and a panel of controls, undo and
redo, drafts, publish, history and rollback, the server's accessibility check shown before publishing, and full
keyboard and screen reader use. It is developed and hosted outside this repository; this repository depends only on
the API above.

## 9. Accessibility (MU13)

WCAG 2.2 AA is the floor; AAA where feasible (contrast 7:1 is offered as a viewer setting, not imposed).
- **Structure:** landmarks, a skip link, one `h1` per page, a correct heading order, and the mode switch as a labelled
  `nav`.
- **Focus:** always visible and never obscured (2.4.11 and 2.4.13 targeted). Boosted navigation moves focus to the new
  page's `h1` and announces the title.
- **Targets:** at least 24 by 24 CSS pixels (2.5.8), 44 for primary actions on touch.
- **Live content:** the live feed never inserts posts under the reader. It announces "N new posts" through a polite
  live region, as a button that inserts them.
- **Long lists:** infinite scroll is an enhancement over paginated URLs, with a "Load more" button, a stable position on
  Back, and footer content that stays reachable.
- **Media:** no keyboard trap in the player; keyboard controls documented; captions and transcripts shown when present.
  The captions policy (Q12): require them on local uploads, generate them, or encourage them.
- **Preferences:** reduced motion, contrast, color scheme and forced colors are respected; reflow at 400% zoom; text
  spacing overrides do not break layouts.
- **Language:** right-to-left layouts with logical CSS properties throughout; all strings translatable.
- **Testing:** axe-core against every modern template in CI (Playwright), visual regression for each mode in light,
  dark and forced colors, keyboard-only walkthroughs, and screen reader passes before each release with NVDA and
  Firefox, VoiceOver and Safari, TalkBack and Chrome, and Orca.

## 10. Look and feel, and dynamism

The "dated" feedback needs a visual direction before templates are written (MU21; options in `2026-11-29-modern-ui-ux-ideas.md`): typography, density, iconography,
color and motion principles, and a component inventory. Deliverable: a design system document and mockups of the
three modes' home, a post or video, and a profile.

Dynamic behaviour, each an enhancement over a working baseline:
- Live updates (the existing live feed), optimistic votes, boosts and follows that roll back and announce on failure.
- Inline reply and compose without leaving the page.
- Keyboard shortcuts (extending `keyboard_shortcuts.html`), for each mode.
- The View Transitions API for navigation, off under reduced motion.
- Installable as a PWA (the service worker and manifests exist), with offline reading of what was loaded.
- Performance budget: largest contentful paint under 2.5 s on a mid-range phone over 4G; usable over Tor with
  JavaScript off.

## 11. Rollout (MU10, MU15, MU16)

- A new domain setting: default UI, `classic` or `modern`. It is what logged-out visitors and users who have not chosen
  get.
- A user setting: UI choice (domain default, classic, modern), with a "switch to classic" link on every modern page.
- Classic stays the default throughout development. Until the modern UI reaches parity (§12), the user setting is
  hidden behind a site setting ("offer the modern UI") so admins can try it first.
- No entitlement check (MU15): customizing a profile needs only an account; customizing a community needs only
  being its moderator.

## 12. Phases (proposed)

| Phase | Scope |
|---|---|
| P0 Foundations | Visual direction and design system (MU21); UI resolution (§3.1); template tree, loader step and compatibility shell (§3.2); cascade layers and token engine (§5.1, 5.3); the domain default and user choice (§11); axe and visual regression in CI. |
| P1 Shell and Community mode | Header, mode switch, navigation, settings. Ported pages: home, community, post, user, compose, search, notifications, settings. Compatibility shell for the rest (MU20). |
| P2 Microblog mode | Lens; timelines; Twitter-style profiles and threads; short-form composer. |
| P3 Tube mode | Lens; grid; watch page with captions and transcript; channels; podcasts and audio player; mini-player. |
| P4 Profile customization | §6 in full, including link verification. |
| P5 Community theming | §7; token storage, versions, validation, moderation log; plain-form editor (§8). |
| P6 Customizer support | Preview endpoint, OAuth scopes, token set API. The customizer application is built alongside, elsewhere. |
| P7 Merged views and remote themes | §7.1 and §7.2: merged community views, token set counterparts of the shipped themes, the admin setting of MU9. |

P2 and P3 can run in parallel after P1. P4 and P5 depend on P0's token engine, not on P2 or P3.

## 13. Open questions

Resolved 2026-11-29: Q1 (MU20), Q6 (MU18), Q8 (MU19), Q11 (outside this repository), Q13 (MU21), Q14 and Q15
(MU15, MU16), Q16 (fixed on its own branch, Join joins every member). 2026-11-30: Q17 (MU28).

- **Q2** Browser support matrix and JS budget: last two versions of evergreen browsers plus Tor Browser and the
  latest Safari on iOS? 60 KB compressed?
- **Q3** In Microblog mode, are Group community posts boosted by people the viewer follows shown? Mastodon shows them
  as boosts.
- **Q4** Mini-player in Tube mode: worth the boosted navigation it needs? It is accessible only if focus and
  announcements are handled on every navigation.
- **Q5** A canonical URL whose object is outside the current mode: render in its home mode (recommended), or stay in
  the current mode with a fallback layout?
- **Q7** Limits: how many pinned posts (Mastodon: 5), profile fields (Mastodon: 4), featured items?
- **Q9** Community theming holders: all moderators, or the owner plus a new "edit community appearance" community
  permission?
- **Q10** Ship a plain-form token editor in this repository (recommended, for no-JS and as an accessible fallback)?
- **Q12** Tube captions policy: required on local uploads, auto-generated by an optional speech-to-text service the
  admin configures, or encouraged only?
## 14. Non-goals

- Replacing or changing the classic UI, its themes or theme code.
- A single-page application, or a client built only on the API.
- Raw CSS, selectors or JavaScript from users or moderators.
- Federating any customization in v1.
- Native mobile apps.
- General API coverage (MU14).
