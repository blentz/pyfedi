# Lemmy `/api/v4` (Lemmy 1.0)

Date: 2026-11-30
Status: built on `feat/lemmy-v4`. The settled rulings of the v3 spec (`2026-11-10-lemmy-v3-design.md`, §6 L1-L4 and §7)
apply unchanged; §9 lists what v4 needed decided anew, each built the conservative way and listed for the owner.

## 1. Goal

A client written for Lemmy 1.0 (lemmy-js-client 1.0, which calls `/api/v4`) works against PieFed as it works against
Lemmy: it signs in, reads the feeds, posts and comments, votes, saves, follows, blocks, reads its notifications,
moderates and administers, each over the code the web and `/api/alpha` already run. Every one of the 148 operations
the client's `http.ts` calls (147 under `/api/v4`, and `/nodeinfo/2.1`, the existing route) is served, either by doing it or by an honest refusal (§7). The image
uploads the client makes with its own `upload()` (`POST /image`, `/account/avatar`, `/account/banner`,
`/community/icon`, `/community/banner`, `/site/icon`, `/site/banner`) are served too.

The reference is lemmy-js-client `1.0.0-low-bandwidth-mode.2` (npm's `latest` on 2026-11-30): its `http.ts` has
exactly the 148 operations, and its `dist/types/*.d.ts` are the request and response types (§8).

## 2. Architecture

v4 is a second adapter over the same handlers v3 uses. Nothing is forked:

- **Blueprint.** `app/lemmy/v4/` is a blueprint of its own, `lemmy_v4`, because its errors have another shape (§6)
  and Flask registers error handlers per blueprint. Its route modules mirror v3's (`site`, `account`, `posts`,
  `comments`, `communities`, `persons`, `inbox`, `moderation`, `admin`, `multi`, `images`).
- **Writes and reads** go through alpha's handlers (`app/api/alpha/utils/*`) or the shared functions v3 already calls
  (`app/shared/*`, `app/admin/community_deletion`, `app/roles`, the web pages' moved-out functions). Where v3 did
  more than rename around an alpha call (the login's second factor, the ban's expiry, the community removal, the
  admin checks, the TOTP setup, the password checks, the media list), that logic is moved into a function both
  versions call, and v3's answers do not change.
- **Shapes.** `app/lemmy/v4/shapes.py` makes v4's types from alpha's dicts. Where a v4 type is a v3 type renamed, it
  is made from v3's shape (`app/lemmy/shapes.py`), so a poll, a gallery or an event is the same Lemmy post in both
  versions (ruling L3), and a comment stub is the same stub.
- **Paging.** `app/lemmy/v4/paging.py` (§4).
- **Arguments.** v3's `app/lemmy/arguments.py` (nulls left out, alpha's names, alpha's schemas) is used as is; v4's
  enums are snake case (`hot`, `subscribed`, `moderator_view`) and are mapped to alpha's names in
  `app/lemmy/v4/names.py`.

## 3. Endpoint map

`/api/v4` paths, grouped. "v3" names the v3 endpoint whose code it shares; "alpha" the alpha handler.

| v4 | over |
|---|---|
| `GET site` | v3's site document (`lemmy_site_data`), reshaped; cached per domain, as it never carries the person's own data in v4 |
| `POST site`, `PUT site`, site icon and banner | refused (§7) |
| `GET /nodeinfo/2.1` | the existing nodeinfo route (outside `/api/v4`, as the client calls it) |
| `POST account/auth/login` | v3's login (TOTP for an account with two-factor login) |
| `POST account/auth/logout`, `register`, `get_captcha`, `password_reset`, `password_change`, `verify_email`, `PUT change_password`, `totp/generate`, `totp/edit` | v3's (totp refused since R1, 2026-11-30: no password in the request) |
| `POST account/auth/resend_verification_email` | the web's resend page (`auth.resend_email`): the same answer whether or not an account has the address |
| `GET account` | v3's `my_user`, as MyUserInfo |
| `DELETE account`, `GET validate_auth`, `GET login/list`, `POST donation_dialog_shown`, settings export, import, save | v3's |
| `GET account/unread_counts` | v3's unread, report and application counts in one |
| `GET account/notification/list`, `POST notification/mark_as_read`, `mark_as_read/all` | PieFed's notifications (§5) |
| `GET account/saved`, `liked`, `read`, `hidden` | alpha's saved and liked lists; a new read (`app/reads/posts.py`) for read and hidden posts |
| `POST account/block/person`, `block/community` | v3's |
| `POST account/block/instance/communities`, `block/instance/persons` | alpha's instance block (§9 V5) |
| `GET account/media/list`, `DELETE account/media` | v3's media list; alpha's image delete, the person's own upload |
| `DELETE account/avatar`, `account/banner`; their uploads | alpha's settings save |
| invites | refused (§7) |
| `GET person`, `person/content`, `person/list`, `POST person/note` | alpha's user, user list and note |
| posts: `GET post`, `post/list`, `POST/PUT/DELETE post`, `like`, `like/list`, `save`, `hide`, `mark_as_read`, `mark_as_read/many`, `lock`, `feature`, `remove`, `report`, `report/resolve`, `site_metadata` | v3's, over alpha's |
| `PUT post/notifications` | alpha's post subscription; `mute` the thread mute (R4, spec 2026-11-30-peertube-pixelfed-completion §12.2) |
| `PUT post/mod_edit` | alpha's moderator NSFW mark and flair |
| comments: `GET comment`, `comment/list`, `comment/list/slim`, `POST/PUT/DELETE comment`, `like`, `like/list`, `save`, `distinguish`, `lock`, `remove`, `report`, `report/resolve` | v3's, alpha's comment lock |
| communities: `GET community`, `community/list`, `community/random`, `POST/PUT/DELETE community`, `follow`, `mod`, `ban_user`, `remove`, `transfer` | v3's |
| `POST community/report`, `PUT community/report/resolve` | the web's community report page (`app.shared.community.report_community`, moved out of the view) and the admin queue's `resolve_report` |
| `PUT community/notifications` | alpha's community subscription |
| community tags | PieFed's community flair (§9 V3) |
| community icon and banner | alpha's community edit |
| `GET community/pending_follows/list`, `POST approve` | empty, refused (§7) |
| multi-communities (`GET/POST/PUT multi_community`, `list`, `entry`, `follow`) | PieFed's feeds, through alpha's feed handlers (§9 V2) |
| `GET report/list` | v3's report queues and the community reports, one query, newest first |
| `GET modlog` | v3's modlog, as ModlogView |
| `GET search`, `GET resolve_object` | v3's |
| `GET federated_instances` | alpha's |
| `GET custom_emoji/list`, `POST/PUT/DELETE custom_emoji` | v3's (the list from the site document's emoji) |
| admin: `add`, `ban`, `purge/*`, `registration_application*`, `users` | v3's; `admin/users` is the admin users page's list |
| `POST admin/instance/block`, `admin/instance/allow` | the federation page's `sync_blocklist` and `sync_allowlist` ('change instance settings'), so the modlog is written as the page writes it |
| taglines, OAuth providers, `POST oauth/authenticate` | refused or empty (§7) |
| `post/warn`, `comment/warn` | the admins' account warning (completion spec §14.12) |
| `POST image`, `GET image/list`, `DELETE image`, `GET image/health` | v3's upload, the admin media list and deletion |

## 4. Paging

v4 pages by cursor: a request sends `page_cursor` and `limit`, an answer is `{items, next_page?, prev_page?}`
(`PagedResponse<T>`). PieFed's lists page by number, so a cursor is the page number, written in decimal; the first
page has none. `next_page` is given when alpha's handler says there is a next page (its own `next_page`), or, where a
handler says nothing, when the page came back full; `prev_page` when the page is past the first. A cursor that is not a
positive page number is refused `couldnt_parse_pagination_token`. `limit` is Lemmy's 1 to 50 (`invalid_fetch_limit`
outside it); alpha's own ceiling (`PAGE_LENGTH`) still applies under it.

The two lists merged from several of PieFed's (the notifications with the messages received, §5, and the modlog's
categories) page by keyset instead: a cursor is the position of the last entry a page answered (its time and id,
`<microseconds>_<id>`, and the notification list's rank between them), each list is read from after that position
over its own visibility rules, at most `limit + 1` rows of each, and there is no `prev_page`. A cursor is a position,
never looked up as a row, so it says nothing of entries the reader may not see; one not of that shape is
`couldnt_parse_pagination_token`. Reading the first
`page × limit` rows of each list and slicing, as they first did, let a deep cursor make every list read that many rows
(§10). Alpha's modlog itself takes no `limit` above PAGE_LENGTH, so no caller reads more than a page of a category.

A thread asked for by depth with no cursor and no limit is v3's whole thread (up to 300 comments, alpha's pages read in
turn), with no `next_page`. `account/saved` and `account/liked` of both kinds merge a page of posts with the same page
of comments, newest first; each item comes once over the pages.

## 5. Notifications

Lemmy 1.0 has one notification list where 0.19 had replies, mentions and messages. It is read from PieFed's own
notifications (the `notification` table, what the web's notification page lists), the person's own, none about
something hidden here (`hidden_notifications`), newest first:

| PieFed notification | Lemmy `kind` | `data` |
|---|---|---|
| a reply to a comment, a comment on a post one follows | `reply` | CommentView |
| a mention in a comment | `mention` | CommentView |
| a mention in a post | `mention` | PostView |
| a new post by a person, community, topic or feed one follows | `subscribed` | PostView |
| a private message | `private_message` | PrivateMessageView |

Each view is built for the person, through the checks alpha's views make (a comment they may not see is not listed,
nor a post they may not read, §9 V7). Other kinds (bans, new followers, reports, moderation notes) are not listed: the
web's notification page shows them. `notification.id` is PieFed's notification's, so marking one read marks that row,
and the unread count is the web's badge, less what is hidden here.

## 6. Errors and auth

- **Errors** are Lemmy 1.0's: `{"error": "<code>"}` with `message` where the code carries one, 401 for
  `incorrect_login`, 404 for `not_found`, 429 `too_many_requests` (0.19's `rate_limit_error` was renamed), 400 for the
  rest. Alpha's message is the code where it names one of Lemmy's (with a space or not: `incorrect login` is
  `incorrect_login`), and 0.19 codes Lemmy 1.0 renamed are renamed (`couldnt_update_post` → `couldnt_update`,
  `site_already_exists` → `already_exists`, `couldnt_find_object` → `resolve_object_failed`,
  `couldnt_find_registration_application` and `token_not_found` → `not_found`). A message that is no code of Lemmy's
  is `{"error": "unknown", "message": "<alpha's message>"}`, as Lemmy answers its own unknown errors. The honest
  refusals keep v3's `not_supported`, which Lemmy has no code for. An endpoint not served is 404 `not_found`, never a
  500.
- **Auth** is v3's: `Authorization: Bearer <jwt>`, alpha's own token, good in all three APIs. v4 adds no cookie: an
  upload sends the header too (lemmy-js-client's `upload()` sends the client's headers). Lemmy 1.0's `stay_logged_in`
  is not asked: a PieFed token lasts as it always does.
- **The login** is v3's, with what Lemmy 1.0 answers before a token: `email_not_verified` for an account whose address
  is not checked yet and `registration_application_is_pending` for one whose application waits, after the password,
  as the web's login sends each to its own page. Both versions share it.
- **Sign-up** is alpha's: no token for an account that cannot act yet (`jwt` left out of the answer).
- **Limits** are v3's buckets, shared by name: the login's, sign-up's, the captcha's, the reset's, the password
  checks', TOTP's, logging out, and alpha's shared ones for posts, comments, messages, uploads, metadata and making a
  community.
- **Private instance**: the gate opens what v3's opens (the site document, the login, sign-up, the captcha, the reset
  and the emailed check), and the resend of the check, as the web's resend page is open.

## 7. Honest refusals and empty answers

v3's (§7 of its spec) apply where the endpoint is the same. New in v4:

| Endpoint | Answer | Why |
|---|---|---|
| `POST site` | `already_exists` | A PieFed site always exists. |
| `post/remove`, `comment/remove` with `remove_children` | `not_supported` | PieFed's removal leaves the replies. |
| `post/report`, `comment/report` with `violates_instance_rules` | `not_supported` | A report goes to the community's moderators; PieFed cannot send one to the admins alone. |
| a report resolve with `conclusion` | `not_supported` | PieFed keeps none. |
| `post/lock`'s and `comment/lock`'s `reason` | not kept | alpha's lock takes none (as v3). |
| `post/mod_edit` with neither `nsfw` nor `tags` | `invalid_request` | nothing to do. |
| `account/liked` `disliked_only` | `not_supported` | PieFed lists upvotes only. |
| `GetPosts` `show_hidden`, `show_read`, `hide_posts_with_media` | ignored | alpha's lists have no such filters; they only narrow a read. |
| a time range on a sort other than `top` | ignored | alpha narrows only Top by a span. |
| `CreateCommunity`/`EditCommunity` `visibility` `private`, `unlisted` | `not_supported` | PieFed's private community never federates; `local_only_private` is it, on edit only (alpha's create cannot). |
| an upvote setting other than `all`, downvote settings that differ for posts and comments | `not_supported` | PieFed has one downvote mode per community and no upvote mode. |
| a community's or tag's `summary` beside a `sidebar` | not kept | one description (v3's not-kept ruling). |
| `community/tag` delete with `delete: false` | `not_supported` | a flair cannot be restored. |
| `person/list` `community_id` | `not_supported` | PieFed cannot list a community's people. |
| modlog kinds PieFed never records (purges, instance allow and block, transfers, warnings, comment locks) | empty | as v3's empty lists. |
| `PUT site`, site icon and banner (upload, delete) | `not_supported` | The site profile is each domain's, edited on the admin site page (v3). |
| `community/pending_follows/list` | empty | PieFed asks no approval of a follow from a Lemmy client. |
| `community/pending_follows/approve` | `not_supported` | (the same) |
| `PUT community/notifications` `mute`, `replies_and_mentions` | `not_supported` / unsubscribe | `replies_and_mentions` is PieFed's default (unsubscribed); `mute` has no match. |
| invites (`POST/DELETE account/invite`, `GET list`) | `not_supported`, empty list | PieFed's invitations are to a community, not to the site. |
| taglines | empty list; writes `not_supported` | PieFed has no taglines. |
| OAuth providers, `POST oauth/authenticate` | `not_supported` | PieFed's OAuth logins are set in its configuration and run on the web. |
| `admin/ban`, `community/ban_user` with `remove_or_restore_data` | as v3's `remove_data` | the community ban leaves content; the site ban purges as alpha's does |
| `admin/ban` with `expires_at` | `not_supported` | v3's ruling: a site ban has no end. |
| `admin/instance/block` with `expires_at` | `not_supported` | PieFed's instance block has no end. |
| `account/login/list` | `{logins: []}` | v3's: no list of tokens. |
| `community/tag` `color` | kept as one of ten colours | §9 V3 |
| `GET multi_community/list` `type_` `subscribed` | the person's followed feeds | |
| `person` `multi_communities_created` | the person's public feeds | |
| `mod_action` notifications | not listed | §5 |
| `PostView.post.report_count` and the like | 0 | alpha's views carry no report counts; the report queue has them. |

## 8. The contract

lemmy-js-client's types are read from its npm package's `dist/types/*.d.ts` by `interop/apps/ts_models.py` into
`tests/fixtures/lemmy_v4_models.json`: every type the operations' answers reach, as objects (each field and whether it
has `?`), string unions, tagged unions (`type_`) and aliases, generics with their parameters. `tests/lemmy_v4_contract.py`
checks an answer strictly: a field without `?` must be there, no field may be null (Lemmy's server leaves out what it
has no value for, so v4 leaves out every `None`), a field the type does not declare is a mistake, a tagged union's
object is checked as the type its tag names. Every endpoint's tests check every answer against its declared type. To
read a newer client: `npm pack lemmy-js-client@<version>`, unpack it, and run
`python3 -m interop.apps.ts_models package/dist/types '<version>' <roots...> > tests/fixtures/lemmy_v4_models.json`
with the roots the fixture records.

No Jerboa or other client contract exists for v4: Jerboa still speaks v3.

## 9. Decisions (for the owner)

Each was built as written, the conservative way where it touches security or policy.

- **V1. Identity.** Nodeinfo is unchanged: it says `lemmy 0.19.11` to Jerboa and PieFed to everyone else (D3), and
  `GET /api/v4/site`'s `version` is PieFed's (v3's ruling). A v4 client that gates on a 1.0 version would see 0.19's
  or PieFed's; none is identified yet. Recommendation: keep it until a v4 client is named.
- **V2. Multi-communities are PieFed's feeds.** v3 left feeds out because Jerboa had no screen for them; Lemmy 1.0 has
  multi-communities, so a feed is one: its name, title, description, owner, its communities as entries, following it
  as joining it. Only the feed's owner edits it or its entries (alpha's rule). A feed's child feeds are not shown.
- **V3. Community tags are PieFed's community flair**, created, edited and deleted by alpha's flair handlers with their
  checks; a post's tags are its flair. Lemmy's ten tag colours map to ten fixed colours; a flair of another colour
  reads as `color01`.
- **V4. Counts in an embedded Person.** Lemmy 1.0 puts `post_count` and `comment_count` in every Person. They are the
  person's real counts where alpha computed them for the viewer (a PersonView: profiles, search, lists) and 0 in a post's
  or comment's creator, as working them out per author would cost two queries per person per page, and the
  viewer-filtered counts must not be replaced by raw totals.
- **V5. Blocking an instance's communities or persons** is PieFed's instance block, which blocks both: the answer and
  `my_user` say so (the instance is listed in both block lists), and either unblock lifts both.
- **V6. Action times.** Lemmy 1.0 says when a post was saved, read, voted on or hidden (`post_actions`); alpha knows
  only that it was. The time given is the Unix epoch, which says "yes, at a time not kept".
- **V7. Unpublished posts.** A scheduled post, a draft or one held for review is readable only by its author, its
  community's moderators and staff who moderate every community, as the Mastodon API's `readable()` now enforces, in
  every Lemmy read and action (§10).
- **V8. No cookie login** (§6): the header only, so no cross-site form can act with a stored token.
- **V9. Settings file.** The export is Lemmy 1.0's UserSettingsBackup (the person's settings as LocalUser, a blocked
  instance in both instance lists); PieFed's own extras (notes, followed people) are not in it. The import reads
  either file as the web's importer does, Lemmy 1.0's two instance lists as one.
- **V10. Who sees a community report**: whoever administers users where the community is (the admin reports
  queue's scope); a person reports only a community they may see.
- **V11. A neutral post carries no counts**: the stand-in alpha shows for a post the viewer may not see (D18, D19)
  has 0 for its score and comments, as it has no text or author.

## 10. Bugs found on the way

- **Unpublished posts through alpha and Lemmy v3** (predates this branch): `GET /api/alpha/post` and `/api/v3/post`
  read a scheduled post, a draft or one held for review to anyone holding its id, and alpha's actions (vote, save,
  reply) acted on one, as the Mastodon API did before its fix. The rule moved from `app/mastodon/readable.py` to
  `app/reads/post.py`, which alpha's single-post read and `a_visible_post` ask.
- **A post's or comment's moderator acknowledgement** carried no counts in v3 but would have in v4 (V11): caught
  in review before it shipped.
- **Unbounded merged reads** (found in review on this branch, fixed before it shipped): `/api/v4/modlog` asked
  alpha's modlog for `page × limit` entries of each category, and the notification list read `page × limit` rows of
  each source, so a deep cursor made every list read that many rows. Both page by keyset now (§4), and alpha's
  `get_modlog` refuses a page or limit below 1 and caps `limit` at PAGE_LENGTH (it took any).
- **A modlog cursor that looked an entry up** (found in review on this branch, fixed before it shipped): the first
  keyset cursor was a ModLog id the server read, so an entry the reader may not see answered otherwise than an id
  nobody holds, and a page started from its hidden time. The cursor is a position now (§4), and alpha's `get_modlog`
  takes a position, never an id. Neither predates the branch.
- **A login for an account that has not finished joining** (predates this branch): v3's and alpha's password login
  handed a token to an account whose application waits for approval, or whose address is unchecked (the token for the
  latter was refused on use, the former's was not). `log_in_with_password` now refuses both, with Lemmy's codes.

## 11. Shared with the apps' administration (2026-11-30, `feat/admin-inapp`)

- The registration decision (v3's and v4's `registration_application/approve`, through alpha's
  `put_registration_approve`) is now the web queue's own (`app.shared.registration`), so it writes the modlog entry
  the queue writes; alpha's copy had lost it (a bug that predates this branch).
- `admin/ban` and v3's `user/ban` reach alpha's ban, whose rule is now the profile's (`app.permissions.ban_refusal`);
  alpha's unban asked `may_ban`, which 'manage users' alone passes, where the web asks 'ban users'
  (`unban_refusal`; a bug that predates this branch).
- The password change, the account deletion and the two-factor setup are `app.shared.account`'s, which PeerTube's app
  now also calls. Lemmy's tokens are JWTs from a password login (with its second factor), the web session's equal; no
  third-party OAuth client holds one, so the apps' local-client rule (completion spec §11.7 O13) has nothing to tell
  apart here.
- An admin's Lemmy lists were already scoped as the web's (`domains_for`, `domain_clause`), with reporters hidden here
  named as a neutral person; the security review of this branch found nothing to change there.

## 12. Since (completion spec 2026-11-30-peertube-pixelfed-completion §14.12)

- `post/warn`, `comment/warn` are PieFed's account warnings, given by who administers the author's account
  (`not_an_admin` for anyone else, a community moderator included; `not_supported` for a remote author).
- `community/report/resolve` with `resolved: false` reopens the report, as the admin queue's Reopen.
