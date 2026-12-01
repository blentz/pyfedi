# PeerTube and Pixelfed client APIs: the gaps closed

Date: 2026-11-30
Status: built on `feat/peertube-pixelfed` (§9), step 6 of the API-completeness plan
(`docs/superpowers/plans/2026-11-07-api-completeness.md`). The rulings recorded in the earlier specs are settled and
apply unchanged: `2026-11-09-peertube-read-api-design.md` (D4, V1-V3), `2026-11-09-peertube-login-design.md` (P1-P5
and the two-factor ruling of 2026-11-30), `2026-11-10-peertube-upload-design.md` (U1-U4),
`2026-10-28-pixelfed-interop-design.md` (R1-R8), `2026-10-29-pixelfed-seeding-design.md` (S1-S3) and
`2026-11-10-pixelfed-app-design.md` (X1-X4, S1-S6). §7 lists what this step needed decided anew; each is built the
conservative way.

## 1. Goal

PeerTube's official app and Pixelfed's official app work against PieFed for everything PieFed has a form of, and every
other operation of the two APIs gets an honest answer in that API's own shape: PeerTube's problem+json, Pixelfed's
(Mastodon's) `{"error": ...}`, an empty list where "none" is true, and a refusal for a write PieFed cannot do. Nothing
claims a success that did not happen.

## 2. The references, and how the gap was measured

- **PeerTube:** `support/doc/api/openapi.yaml` of Chocobozzz/PeerTube at tag v8.3.2 (the current release on
  2026-11-30): 305 operations.
- **Pixelfed:** `routes/api.php` of pixelfed/pixelfed at tag v0.15.2 (the current release): 324 operations once
  `Route::group` prefixes are applied, Pixelfed's Mastodon routes, `/api/v1.1`, `/api/v1.2`, `/api/v2`, `/api/v2.1`,
  `/api/pixelfed/v1`, `/api/v0/groups`, `/api/admin` and `/api/landing` included. Nine of them are federation or
  storage paths of Pixelfed's own (`/f/inbox`, `/users/{username}/inbox`, `/i/actor*`, `/stories/{username}/{id}`,
  `/storage/...`, `/f/block_sync`), out of scope: PieFed federates at its own actor and inbox paths.
- **The apps' use**, read from their public source:
  - PeerTube's app: `framasoft/peertube/mobile-application` v2.3.0 (Flutter). Every `getApiUrl`/`getApiBaseUrl` call
    with its `httpService` method: 97 operations of the openapi file, plus `/client/locales/{locale}/server.json`
    (served) and `/api/v1/users/autocomplete` (not in the openapi file, not served: the collaborator picker, refused
    with it, §3.6). NewPipe's use (W2.1) is a subset, already all served.
  - Pixelfed's app: `pixelfed/pixelfed-rn` tag v2.0.1 (`src/lib/api.ts` and the sign-up screens): 94 operations of
    `routes/api.php`, plus `/api/v2/config` (served; it is in Pixelfed's web routes) and `/api/v2.1/config` with
    `/api/v1.1/direct/conversations/*`, which the 2.0.1 release calls (found on the emulator, spec
    2026-11-10-pixelfed-app-design §5) and which are served.
- **Served** is computed as earlier steps did: every `@bp.route` path and method in `app/` (with its blueprint's
  prefix), matched segment by segment against the reference path, a literal only against a literal (so
  `/api/v1/videos/<video_id>` does not count as serving `/api/v1/videos/ownership`) and an `int:` argument only against
  an id. A path another API owns with another shape is not counted: `GET /api/v1/accounts` is Mastodon's (`id[]`),
  and `/f/block_sync` is PieFed's feed route.

| | Operations | Served before | App's operations | App's served before |
|---|---|---|---|---|
| PeerTube | 305 | 56 | 97 | 54 |
| Pixelfed | 324 | 129 | 94 | 73 |

The full list of what was not served, each with its answer, is the appendix (§10). Tier A is what the official app
calls, R the rest, X out of scope.

## 3. PeerTube: how each maps

Every route is on the `peertube` blueprint, takes the app's token where PeerTube's does (`app.peertube.auth.signed_in`,
optional for reads), refuses in PeerTube's problem+json (`app.peertube.entities.problem`), and reads through the read
layer (`app/reads/`), the local-only rules (`app/local_only.py`) and the gate in front of every id argument
(`app/hidden_routes.py`). Lists page by `start` and `count`, `count` clamped to 100 as PeerTube clamps it, through the
existing `entities.paged`: one query with an offset and a limit, never several lists read to `start + count` each.

### 3.1 App-critical

- **Reporting (`POST /abuses`)**: the official app's report screen. `video.id` reports the video's post, `comment.id`
  a comment, `account.id` a person, through PieFed's report (`app.shared.post.report_post`,
  `app.shared.reply.report_reply`, and `app.shared.user.report_user`, the web's profile report), with their duplicate and
  rate checks. Answers `{abuse: {id}}` as PeerTube does. The older `POST /videos/{id}/abuse` keeps its answer.
- **Avatar (`POST /users/me/avatar/pick`, `DELETE /users/me/avatar`)**: the profile page's upload and removal (the
  shared avatar save the Mastodon API's `update_credentials` uses, and `remove_avatar_of`). Answers `{avatars: [...]}`.
- **Replies (`GET /videos/{id}/comments/{commentId}/replies`, PeerTube 8.3)**: the comment's direct replies, paged,
  each with its own `totalReplies`, from the same subtree the thread read gives (`app.reads.replies`), so a reply the
  thread would hide is hidden here.
- **Server stats (`GET /server/stats`)**: the instance's counts the web's about page and nodeinfo give: local users,
  local and total posts and comments (`totalVideos` and `totalLocalVideos` count video posts), communities as
  channels; `totalVideoViews` 0 (no views are counted, W2.1). Cached per domain as nodeinfo is.
- **Video file token (`POST /videos/{id}/token`)**: the app asks it only to cast an Internal (local-only) video. Files
  here need no token, so the answer is `{files: {token: "", expires}}` for a video the viewer may read, 404 otherwise.
- **Sign-up**: `POST /users/register` and `/users/registrations/request` (an application, its `registrationReason` as
  the web form's answer) go through the web form's rules (`app.auth.util.register_user_from_api`), at the web form's
  rate. PeerTube's register never issues a token (204), so nothing changes there: an account that must confirm its
  address or wait for approval signs in once it may (the login refuses it until then). `/api/v1/config`'s `signup`
  now says what the registration mode says (`allowed` when open or by application, `requiresApproval` for the
  latter, `requiresEmailVerification` as the site requires it). The resend endpoints are the web's resend page
  (`verification_resent`, 204 whether or not the address has an account); `verify-email` takes the emailed check's
  token through `confirm_email`, as Lemmy's `verify_email` does, for the account it names only.
- **Password reset (`POST /users/ask-reset-password`)**: the web's reset request (`password_reset_requested`), 204
  whatever the address, so it tells nobody which addresses have accounts. The reset itself is the emailed link's web
  page (`POST /users/{id}/reset-password` is refused).
- **Playlists**: none are kept. `GET /video-playlists/privacies` names PeerTube's three; `videos-exist` answers each
  video asked with `[]`; creating one is refused (403 with the reason); any playlist id is 404.
- **Channels (V2: a channel is a community)**: `POST /video-channels` makes a video community through the alpha API's
  community create (`app.api.alpha.utils.community.post_community`), with the web's rules on who may make one; `name`
  is its name, `displayName` its title, `description` its description, `support` dropped. `PUT` edits title and
  description through alpha's edit (the owner or a moderator, as the web's edit page); `DELETE` deletes through the
  shared delete (`app.shared.community.delete_community`, the owner as on the web). Avatar and banner pick and delete
  are the community's icon and banner, through alpha's edit and its image upload.
- **Channel activities, collaborators**: activities answers empty (PieFed keeps a moderation log, not PeerTube's
  activity feed). Collaborators are the community's moderators other than its owner, listed as accepted; inviting and
  removing one is refused, as moderators are appointed on the web.
- **Video stats**: zeros and empty series. PieFed counts no views (W2.1), so this is what is known.
- **Captions**: writes refused; `/api/v1/config` already says captions are off.
- **Comments on my videos (`GET /users/me/videos/comments`)**: the comments on the person's own video posts that they
  may read, newest first, as PeerTube's creator screen lists them. `approve` is 404: no comment waits for approval here.
- **Download (`GET /download/videos/generate/{id}`)**: a redirect to the largest of the video's files, for a video the
  viewer may read.

### 3.2 The person's own

- **Blocks**: `users/me/blocklist/accounts` lists, adds and removes the person's account blocks, and
  `users/me/blocklist/servers` their instance blocks, through the shared block functions the web and the Mastodon API
  call. `blocklist/status` answers for the asked accounts and hosts whether the person blocks them; the server-level
  half (`blockedByServer`) is, for a host, whether the site banned it (its public list of blocked instances, which
  the web's instances page shows anyone), and for an account false, as a banned account is not found here at all.
- **Subscriptions**: `GET users/me/subscriptions/{handle}` is the channel when the person has joined it, else 404.
- **Reports**: `GET users/me/abuses` lists the person's own reports (`Report.reporter_id`), newest first. A report's
  messages are empty: PieFed keeps none.
- **Ratings**: `GET accounts/{name}/ratings` is the person's own votes on videos (another's is 403, as PeerTube);
  `rating` filters likes or dislikes.
- **Sessions**: `GET users/{id}/token-sessions` lists the person's own OAuth tokens on this domain, and its revoke
  revokes one, as the web's settings page revokes an app; another person's id is 403.
- **Followers**: `accounts/{name}/followers` lists a person's followers as the Mastodon API lists them (its rule on
  whose list is shown); `video-channels/{handle}/followers` is the community's subscribers to its moderators alone, as
  the web's subscribers page, and 403 to anyone else.
- `new-feature-info/read` is accepted (no feature info is shown, so there is none unread); `metrics/playback` is taken
  and kept nowhere, as `views` is.

### 3.3 Uploads

The legacy single-request `POST /videos/upload` (multipart `videofile`, `channelId`, `name`) goes through the resumable
upload's own code (`app.peertube.upload`): the same checks before a byte is kept, the same finishing, the same post.

### 3.4 What PieFed has no form of

| Group | Answer |
|---|---|
| Live (`POST /videos/live`), imports, channel syncs, studio, file replacement, captions, runners, client logs, client config | refused, 403 with the reason; the config already says each is off |
| Live, playlist, import, ownership, export, embed-privacy, source and plugin ids | 404 |
| Ownership lists, exports, my imports, a video's passwords, account syncs, account watched words and tag policies, channel activities | empty |
| Player settings | PeerTube's defaults on GET; PUT refused |
| Administration PieFed has no matching admin page for: adding or editing users, deleting a registration, deleting an abuse, account blocks and blocklist subscriptions, jobs, config, instance images, homepage edit, server follows, redundancy, debug, logs, plugins, blacklist, all comments, transcoding, server watched words and tags | 401 without a token, else 403 (§3.5; the users, registrations, abuses and server blocklist of servers are served there) |
| `DELETE users/me` (PeerTube sends no password), password reset by id, notification settings, contact form, give-ownership | refused, with the web page that does it (two-factor and the password: §3.6) |
| `/static/*`, `/feeds/*` | 404: PieFed's files and feeds are at its own paths |

## 4. Pixelfed: how each maps

Every route is on the `mastodon` blueprint, as `app/mastodon/pixelfed.py` is, with Mastodon's token rules
(`app.mastodon.auth`), Mastodon's error shape, and W1's reads. Pixelfed's `/api/pixelfed/v1/*` paths are the same
operations as `/api/v1.1/*`: each served one is registered under both.

### 4.1 App-critical

- `POST /api/v1/accounts/update_credentials`: the official app changes the avatar with a POST. It is the PATCH's
  handler.
- `GET /api/v1/tags/{id}/related`: `[]` (PieFed keeps no related tags), 404 for no such tag.
- `GET /api/v1.2/stories/mention-autocomplete?q=`: the accounts the person follows whose name starts with `q`, at
  most 20, as Pixelfed answers.
- `POST /api/v1.2/stories/publish`: served (2026-11-30, §4.3). S4's condition, an app that uses it, is met by pixelfed-rn
  2.0.1.
- Sign-up in the app (`/api/auth/app-code-verify`, `/api/auth/onboarding`): refused (§7 O6).
- `/api/admin/*`: mapped onto the admin pages where they do the same (§11.4); the rest 403 for everyone.
- The older chat API (`/api/v1.1/direct/thread*`), which the public 2.0.1 source calls: `thread` reads a conversation
  with one person, `send` sends to one, `message` deletes the person's own message, `read`, `mute` and `unmute` act on
  the conversation, through the same functions as `/api/v1.1/direct/conversations` (`app.mastodon.direct`). `media`
  is the conversations API's media send.

### 4.2 The rest

- `POST /api/v1/avatar/update` (multipart `avatar`): the avatar upload, as update_credentials'.
- `GET /api/v1/statuses/{id}/card`: the status's card as the status carries it, `{}` with none.
- `GET /api/v1/discover/posts`: `discover/posts/trending`.
- `GET /api/v2/streaming/config`: streaming off (`{"enabled": false}` in Pixelfed's shape).
- `GET /api/v1.1/accounts/timelines/home`, `accounts/{id}/posts`: the home timeline and an account's statuses, as
  Pixelfed statuses (`_pe`).
- `login-activity`, `emails-from-pixelfed`, `compose/search/location`, `archive/list`, `collections/accounts/{id}`:
  `[]`. `two-factor` says whether two-factor login is on. `apps-and-applications` lists the apps the person has
  authorised here and revokes one, as the web's settings page.
- `/api/landing/v1/directory`: this domain's own people who chose to be found, as the web's people page lists them
  (`directory_people`), twenty a page by a cursor that is a position, in Laravel's cursor-page shape, which PieFed's
  own discovery reads from Pixelfed servers.
- `directory/listing` is Pixelfed's listing for pixelfed.org's server directory, given to a holder of its submission
  key: none is set up here, which Pixelfed answers 404.
- `/api/v2.1/account/timeline/settings`: GET the defaults PieFed's timelines follow; POST refused unless it asks for
  exactly those.
- `/api/pixelfed/v1/web/settings`: GET the defaults; POST refused. `POST /api/pixelfed/v1/app/settings` refused.
- `POST /api/v1.1/status/create`: `POST /api/v1/statuses`, the same fields.
- The older stories carousel (`/api/v1.1/stories/carousel`, `/api/pixelfed/v1/stories/carousel`) is Pixelfed's
  `carousel`, whose shape is its `selfCarousel`'s, served (S5).
- Change-password and `remove/permanent`: served since ruling R1 (§11.5). Refused: collections add, archive add, in-app registration and invites
  (`/api/v1.1/auth/*`), `/api/v1/admin/domain_blocks`. 404: groups (`/api/v0/groups/*`, as a Pixelfed with groups
  off), collections and places by id, archive remove.
- `GET /api/service/health-check`: `OK`.

## 5. Shared code

Every write runs through a shared function the web or an earlier API already calls: reports
(`app.shared.post.report_post`, `app.shared.reply.report_reply`, `app.shared.user.report_user`), blocks, joining,
community create, edit and delete, the avatar, the chat's send. Two checks moved:

- `app.shared.community.creation_restricted`: the web's create page's admin-only rule, which that page now calls and
  the shared create (every API's) asks too, with the page's day-old-account rule (§9.2).
- `app.mastodon.direct.mark_read`: the conversations API's read marking, which the older thread API calls.

## 6. Security

- No login path is added: PeerTube's token endpoint is the existing one (`log_in_with_password`, with its second
  factor). Sign-up issues no token. Account deletion, password change and two-factor setup are refused, so no app
  token can do what the web asks a password for.
- Every list pages with one bounded query (`count` and `limit` clamped), never `start + count` rows of several lists.
- Every id argument is in `app/hidden_routes.py`'s table, and every route answers a hidden row as one nobody holds.
- A person reaches only their own tokens, reports, votes, blocks and comments-on-my-videos.

## 7. Decisions for the owner

Built the conservative way; each can be revisited.

- **O1. Sign-up from PeerTube's app** is served with the web form's rules and no token (PeerTube's own register issues
  none). Pixelfed's in-app sign-up stays refused (O6).
- **O2. Channel management** (create, edit, delete, icon, banner) is served through alpha's community code and the
  web's permissions. Collaborators are read-only: appointing moderators stays on the web.
- **O3. Video stats** answer zeros: no views are counted. Refusing instead would break the creator screen.
- **O4. Administration through apps** (revised 2026-11-30, §11): mapped where PieFed's admin pages do the same, for
  a token holding the admin scopes. As first written, it was refused for admins too: PeerTube's admin API, Pixelfed's `/api/admin/*` and
  Mastodon's `admin/domain_blocks`. Mapping them would add a second admin surface with its own permission checks.
- **O5. Account deletion, password change, two-factor setup** (revised 2026-11-30, §11): PeerTube's password change
  and two-factor through the instance's local client alone; the rest stays refused. As first written, all were refused; the web asks for the
  password.
- **O6. Pixelfed's in-app sign-up** (revised by ruling R5, §12.3): served, with a code PieFed mails itself. As first
  written it was refused: its flow verifies a code mailed by Pixelfed's own mailer.
- **O7. `GET /api/v1/accounts`** stays Mastodon's; PeerTube's account list, an admin listing, is not served there.
- **O8. The video file token** is an empty string: files need none here.
- **O9. `blockedByServer`** is the site's public instance ban for a host and false for an account (see §3.2).
- **O10. Community creation through every API** now follows the web's create page: refused to a non-admin on a site
  that keeps creation to its admins, and to an account less than a day old (unless exempt from account limits). This
  closes a gap that predates this branch (§9.2); apps that made communities for brand-new accounts now get a 400.
- **O11. Pixelfed's groups and the server-directory listing**, its older link sign-up (`/api/v1.1/auth/iar`, `iarc`,
  `iarpfc`, `iarer`) and admin invites answer 404, as a Pixelfed with each switched off does; Pixelfed's apps read
  that as "not offered". Its code sign-up answers 404 where the web takes no sign-ups (§12.3).

## 8. Gates

Tests first for every endpoint and bug; the full suite with no failure and no warning; changed lines and branches
covered (`tests/check_changed_line_coverage.py`); every new module's floor in `coverage_floors.ini` at 100; fuzz seeds
for every new rule; ruff clean.

## 9. What was built

### 9.1 Served, before and after

Counted as §2 counts them, with every rule the url map has (decorators and the two tables, `app.peertube.absent` and
`app.mastodon.pixelfed_more`'s aliases):

| | Operations | Before | After | Not served, and why | App's operations, before → after |
|---|---|---|---|---|---|
| PeerTube | 305 | 56 | 300 | `/static/*` (4): PeerTube's file paths, PieFed's files are at its own (Flask's static route answers 404); `GET /api/v1/accounts` is Mastodon's (O7) | 54 → 97 of 97 |
| Pixelfed | 324 | 129 | 314 (315 after §11) | 9 federation and storage paths of Pixelfed's own (§2); `POST /api/v1.2/stories/publish`, ruled unbuilt (S4/S5), served since (§11) | 73 → 93 of 94, then 94 of 94 (§11) |

Of PeerTube's 244 newly served operations, 42 are mapped onto what PieFed has (reports, the avatar, replies,
sign-up, channels, blocks, sessions, ratings, followers, statistics, the single-request upload) and 202 are §3.4's
honest answers: 77 administration refused, 71 writes refused, 32 404s, 20 empty answers, 2 accepted. Of Pixelfed's
185: 28 mapped (with the older chat API), 22 aliases of served operations, 78 404s (groups alone are 62), 27
administration refused, 18 writes refused, 12 empty lists.

### 9.2 Bugs found and fixed

- **Security, predates this branch:** every API's community create (alpha's, Lemmy's v3 and v4, and now PeerTube's
  channels) made a community for a non-admin on a site that keeps community creation to its admins, and for an account
  less than a day old, both of which the web's create page refuses. The shared create now asks both (O10).
- **Security, found in review of this branch:** PeerTube's download (`/download/videos/generate/<id>`) redirected to
  its video's first file whatever it was: a peer's URL for a remote file's video, or a post's `javascript:` or `data:`
  URL, an open redirect on our domain; a video with no file was a 500. It redirects now only to an http(s) URL on one
  of this site's hosts, else 404 in PeerTube's shape.

### 9.3 Gates

Measured with the local runner (`./run_tests.sh`, six workers), the full suite with branch coverage:

- 38,858 passed, 6 skipped, no warnings. Four failed in that run: one test of this branch's own assertion (a
  `startswith` compiles to `LIKE`; fixed and passing since), and the three tests of `test_no_first_domain_literal`,
  which list tracked files with `git ls-files` and cannot inside the local container from a git worktree (its `.git`
  names a directory outside the mount). Run on the host, all three pass. The first full run also met
  `test_lemmy_v4_account::test_the_password_is_reset_and_changed` once (a token checked in the second its password
  changed); it passes alone and passed in the second run, and nothing of this branch touches it.
- `tests/check_changed_line_coverage.py coverage.json myfedi --branches`: every added line executed and every branch
  taken.
- `tests/check_coverage_floors.py`: all 299 floors met; every `app/peertube` module and the two new Pixelfed modules
  have a floor of 100.
- `ruff check .`: clean.
- Fuzz seeds: 183 new for `routes_peertube`, 98 for `routes_mastodon`; every seed replays within the oracle.
  `KEPT` (inline imports) unchanged at 84. Allowlists changed: `app/hidden_routes.py` names each new argument and
  `app/login_gate.py` opens PeerTube's sign-up, check and reset (as the web's pages are) and Pixelfed's health check.

## 10. Appendix: the gap

Every operation not served before this step, with its tier and answer. "Admin: refused" is 401 without a token and
403 with one.

### PeerTube (openapi.yaml, v8.3.2)

| Tier | Operations | Answer | Mapping |
|---|---|---|---|
| A | `GET /download/videos/generate/{videoIdOrUUID}` | mapped | 302 to the video's largest file (fileDownloadUrl) |
| A | `POST /api/v1/users/ask-send-verify-email`, `POST /api/v1/users/registrations/ask-send-verify-email` | mapped | the web's resend, same answer either way |
| A | `POST /api/v1/users/{id}/verify-email`, `POST /api/v1/users/registrations/{registrationId}/verify-email` | mapped | the emailed check's token (confirm_email) |
| A | `POST /api/v1/users/ask-reset-password` | mapped | the web's reset request, 204 either way |
| A | `GET /api/v1/users/me/videos/comments` | mapped | comments on the person's own videos |
| A | `POST /api/v1/users/me/avatar/pick`, `DELETE /api/v1/users/me/avatar` | mapped | the profile page's avatar upload and removal |
| A | `POST /api/v1/users/register` | mapped | the web form's rules (register_user_from_api); no token |
| A | `POST /api/v1/users/registrations/request` | mapped | an application, as register with a reason |
| A | `POST /api/v1/videos/{id}/token` | mapped | files need no token here: an empty one |
| A | `GET /api/v1/videos/{id}/stats/overall`, `GET /api/v1/videos/{id}/stats/retention`, `GET /api/v1/videos/{id}/stats/timeseries/{metric}` | empty | no views are counted (V, W2.2): zeros and empty series |
| A | `POST /api/v1/abuses` | mapped | PieFed's report of a post, comment or account |
| A | `POST /api/v1/videos/{id}/captions/generate`, `PUT /api/v1/videos/{id}/captions/{captionLanguage}`, `DELETE /api/v1/videos/{id}/captions/{captionLanguage}` | refused | captions are not kept (config) |
| A | `POST /api/v1/video-channels` | mapped | a video community, through alpha's community create |
| A | `PUT /api/v1/video-channels/{channelHandle}`, `DELETE /api/v1/video-channels/{channelHandle}` | mapped | alpha's community edit and delete |
| A | `GET /api/v1/video-channels/{channelHandle}/activities` | empty | no activity log in this form |
| A | `POST /api/v1/video-channels/{channelHandle}/avatar/pick`, `DELETE /api/v1/video-channels/{channelHandle}/avatar`, `POST /api/v1/video-channels/{channelHandle}/banner/pick`, `DELETE /api/v1/video-channels/{channelHandle}/banner` | mapped | alpha's community icon and banner |
| A | `GET /api/v1/video-playlists/privacies` | mapped | PeerTube's privacy names |
| A | `POST /api/v1/video-playlists` | refused | no playlists are kept |
| A | `PUT /api/v1/video-playlists/{playlistId}`, `DELETE /api/v1/video-playlists/{playlistId}`, `GET /api/v1/video-playlists/{playlistId}/videos`, `POST /api/v1/video-playlists/{playlistId}/videos`, `POST /api/v1/video-playlists/{playlistId}/videos/reorder`, `PUT /api/v1/video-playlists/{playlistId}/videos/{playlistElementId}`, `DELETE /api/v1/video-playlists/{playlistId}/videos/{playlistElementId}` | 404 | no playlist exists |
| A | `GET /api/v1/users/me/video-playlists/videos-exist` | empty | each video in no playlist |
| A | `GET /api/v1/videos/{id}/comments/{commentId}/replies` | mapped | a comment's replies, as the thread's subtree |
| A | `POST /api/v1/videos/{id}/comments/{commentId}/approve` | 404 | no comment waits for approval here |
| A | `GET /api/v1/server/stats` | mapped | the instance's counts |
| A | `GET /api/v1/video-channels/{channelHandle}/collaborators` | mapped | the community's moderators |
| A | `POST /api/v1/video-channels/{channelHandle}/collaborators/invite`, `DELETE /api/v1/video-channels/{channelHandle}/collaborators/{collaboratorId}` | refused | moderators are added and removed on the web |
| R | `GET /feeds/video-comments.{format}`, `GET /feeds/videos.{format}`, `GET /feeds/subscriptions.{format}`, `GET /feeds/podcast/videos.xml` | 404 | PieFed's feeds are its RSS per community and person, linked from their pages |
| R | `GET /api/v1/accounts/{name}/followers` | mapped | the person's followers, as Mastodon's API lists them |
| R | `GET /api/v1/accounts` | left as is | Mastodon's GET /api/v1/accounts (id[]) owns the path |
| R | `GET /api/v1/config/custom`, `PUT /api/v1/config/custom`, `DELETE /api/v1/config/custom` | admin: refused | site settings are the admin pages |
| R | `POST /api/v1/config/instance-banner/pick`, `DELETE /api/v1/config/instance-banner`, `POST /api/v1/config/instance-avatar/pick`, `DELETE /api/v1/config/instance-avatar`, `POST /api/v1/config/instance-logo/{logoType}/pick`, `DELETE /api/v1/config/instance-logo/{logoType}` | admin: refused | site images are the admin pages |
| R | `GET /api/v1/custom-pages/homepage/instance` | 404 | no PeerTube homepage, as PeerTube with none |
| R | `PUT /api/v1/custom-pages/homepage/instance`, `GET /api/v1/users/{id}`, `PUT /api/v1/users/{id}`, `DELETE /api/v1/users/{id}`, `POST /api/v1/users/{id}/block`, `POST /api/v1/users/{id}/unblock`, `GET /api/v1/videos/comments`, `DELETE /api/v1/videos/{id}/hls`, `DELETE /api/v1/videos/{id}/web-videos`, `POST /api/v1/videos/{id}/transcoding`, `GET /api/v1/server/blocklist/accounts`, `POST /api/v1/server/blocklist/accounts`, `DELETE /api/v1/server/blocklist/accounts/{accountName}`, `GET /api/v1/server/blocklist/servers`, `POST /api/v1/server/blocklist/servers`, `DELETE /api/v1/server/blocklist/servers/{host}`, `GET /api/v1/server/blocklist/subscriptions`, `POST /api/v1/server/blocklist/subscriptions`, `DELETE /api/v1/server/blocklist/subscriptions/{id}`, `GET /api/v1/server/blocklist/public-log`, `PUT /api/v1/server/redundancy/{host}`, `GET /api/v1/server/redundancy/videos`, `POST /api/v1/server/redundancy/videos`, `DELETE /api/v1/server/redundancy/videos/{redundancyId}`, `GET /api/v1/server/debug`, `POST /api/v1/server/debug/run-command`, `GET /api/v1/server/logs`, `GET /api/v1/server/audit-logs`, `GET /api/v1/plugins`, `GET /api/v1/plugins/available`, `POST /api/v1/plugins/install`, `POST /api/v1/plugins/update`, `POST /api/v1/plugins/uninstall`, `GET /api/v1/plugins/{npmName}`, `PUT /api/v1/plugins/{npmName}/settings`, `GET /api/v1/plugins/{npmName}/registered-settings`, `GET /api/v1/automatic-tags/server/available`, `GET /api/v1/automatic-tags/policies/server/videos`, `PUT /api/v1/automatic-tags/policies/server/videos`, `GET /api/v1/watched-words/server/lists`, `POST /api/v1/watched-words/server/lists`, `PUT /api/v1/watched-words/server/lists/{listId}`, `DELETE /api/v1/watched-words/server/lists/{listId}`, `GET /api/v1/watched-words/server/subscriptions`, `POST /api/v1/watched-words/server/subscriptions`, `DELETE /api/v1/watched-words/server/subscriptions/{id}` | admin: refused |  |
| R | `POST /api/v1/jobs/pause`, `POST /api/v1/jobs/resume`, `GET /api/v1/jobs/{state}`, `POST /api/v1/jobs/{jobType}/{jobId}/cancel` | admin: refused | PieFed's jobs are Celery's, not PeerTube's |
| R | `GET /api/v1/server/followers` | empty | no server follows this one as PeerTube servers do |
| R | `DELETE /api/v1/server/followers/{handle}`, `POST /api/v1/server/followers/{handle}/reject`, `POST /api/v1/server/followers/{handle}/accept`, `POST /api/v1/server/following`, `DELETE /api/v1/server/following/{hostOrHandle}` | admin: refused | PieFed follows no servers |
| R | `GET /api/v1/users`, `POST /api/v1/users` | admin: refused | accounts are administered on the web |
| R | `GET /api/v1/users/{id}/token-sessions` | mapped | the person's own tokens (user settings, apps) |
| R | `GET /api/v1/users/{id}/token-sessions/{tokenSessionId}/revoke` | mapped | revokes one of their own tokens |
| R | `POST /api/v1/users/{id}/reset-password` | refused | the emailed link resets on the web's page |
| R | `POST /api/v1/users/{id}/two-factor/request`, `POST /api/v1/users/{id}/two-factor/confirm-request`, `POST /api/v1/users/{id}/two-factor/disable` | refused | two-factor is set up on the web |
| R | `POST /api/v1/users/{userId}/imports/import-resumable`, `PUT /api/v1/users/{userId}/imports/import-resumable`, `DELETE /api/v1/users/{userId}/imports/import-resumable` | refused | no PeerTube archive is imported |
| R | `GET /api/v1/users/{userId}/imports/latest`, `DELETE /api/v1/users/{userId}/exports/{id}`, `POST /api/v1/videos/ownership/{id}/accept`, `POST /api/v1/videos/ownership/{id}/refuse`, `DELETE /api/v1/videos/ownership/{id}`, `POST /api/v1/video-channels/ownership/{id}/accept`, `POST /api/v1/video-channels/ownership/{id}/refuse`, `DELETE /api/v1/video-channels/ownership/{id}` | 404 |  |
| R | `POST /api/v1/users/{userId}/exports/request` | refused | PieFed's export is the settings page's |
| R | `GET /api/v1/users/{userId}/exports`, `GET /api/v1/users/me/videos/imports`, `GET /api/v1/videos/{videoIdOrUUID}/ownership`, `GET /api/v1/video-channels/{channelHandle}/ownership`, `GET /api/v1/accounts/{name}/video-channel-syncs` | empty |  |
| R | `DELETE /api/v1/users/me` | mapped (§14.7) | the settings page's deletion, after `currentPassword` and the code |
| R | `GET /api/v1/users/me/subscriptions/{subscriptionHandle}` | mapped | one subscription: the community if joined |
| S | `PUT /api/v1/users/me/notification-settings` | served (R6) | mapped onto `email_unread`: §12.4 |
| R | `POST /api/v1/users/me/new-feature-info/read` | accepted, nothing kept | no feature info is shown, so already read |
| R | `POST /api/v1/users/registrations/{registrationId}/accept`, `POST /api/v1/users/registrations/{registrationId}/reject`, `DELETE /api/v1/users/registrations/{registrationId}`, `GET /api/v1/users/registrations` | admin: refused | applications are reviewed on the web |
| R | `GET /api/v1/videos/ownership`, `GET /api/v1/video-channels/ownership` | empty | no ownership change is ever offered |
| R | `POST /api/v1/videos/{videoIdOrUUID}/give-ownership`, `POST /api/v1/video-channels/{channelHandle}/give-ownership` | refused | a post's author is fixed; a community's owner is moved on the web |
| R | `POST /api/v1/videos/{id}/studio/edit`, `POST /api/v1/runners/jobs/{jobUUID}/files/videos/{videoIdOrUUID}/studio/task-files/{filename}` | refused | studio editing is off (config) |
| R | `GET /api/v1/videos/{id}/stats/user-agent` | empty | no views are counted (V, W2.2): zeros and empty series |
| R | `POST /api/v1/videos/upload` | mapped | the single-request upload, through the resumable path |
| R | `POST /api/v1/videos/imports`, `POST /api/v1/videos/imports/{id}/cancel`, `POST /api/v1/videos/imports/{id}/retry`, `DELETE /api/v1/videos/imports/{id}` | refused | imports are off (config) |
| R | `POST /api/v1/videos/live` | refused | live is off (config) |
| R | `GET /api/v1/videos/live/{id}`, `PUT /api/v1/videos/live/{id}`, `GET /api/v1/videos/live/{id}/sessions`, `GET /api/v1/videos/{id}/live-session` | 404 | no live video exists |
| R | `GET /api/v1/videos/{id}/source` | 404 | the source is not offered for download |
| R | `DELETE /api/v1/videos/{id}/source/file`, `POST /api/v1/videos/{id}/source/replace-resumable`, `PUT /api/v1/videos/{id}/source/replace-resumable`, `DELETE /api/v1/videos/{id}/source/replace-resumable` | refused | replacing a file is off (config) |
| R | `GET /api/v1/users/me/abuses` | mapped | the person's own reports |
| R | `GET /api/v1/abuses`, `PUT /api/v1/abuses/{abuseId}`, `DELETE /api/v1/abuses/{abuseId}` | admin: refused | reports are handled on the web |
| R | `GET /api/v1/abuses/{abuseId}/messages` | empty | the reporter's own report: no messages are kept |
| R | `POST /api/v1/abuses/{abuseId}/messages`, `DELETE /api/v1/abuses/{abuseId}/messages/{abuseMessageId}`, `POST /api/v1/video-channels/{channelHandle}/video-playlists/reorder`, `PUT /api/v1/player-settings/videos/{id}`, `PUT /api/v1/player-settings/video-channels/{channelHandle}` | refused |  |
| R | `POST /api/v1/videos/{id}/blacklist`, `PUT /api/v1/videos/{id}/blacklist`, `DELETE /api/v1/videos/{id}/blacklist`, `GET /api/v1/videos/blacklist` | admin: refused | moderation is on the web |
| R | `GET /api/v1/videos/{id}/embed-privacy`, `PUT /api/v1/videos/{id}/embed-privacy`, `GET /api/v1/videos/{id}/embed-privacy/allowed` | 404 | no embed policy is kept |
| R | `GET /api/v1/videos/{id}/passwords` | empty | no password is kept (ruling U1) |
| R | `POST /api/v1/videos/{id}/passwords`, `PUT /api/v1/videos/{id}/passwords`, `DELETE /api/v1/videos/{id}/passwords/{passwordId}` | refused | password-protected videos are refused (ruling U1) |
| R | `GET /api/v1/video-channels` | mapped | the communities, as search/video-channels |
| R | `GET /api/v1/video-channels/{channelHandle}/followers` | mapped | the community's members, as the web shows |
| R | `POST /api/v1/video-channels/{channelHandle}/import-videos`, `POST /api/v1/video-channel-syncs`, `DELETE /api/v1/video-channel-syncs/{channelSyncId}`, `POST /api/v1/video-channel-syncs/{channelSyncId}/sync` | refused | channel syncs are off (config) |
| R | `GET /api/v1/player-settings/videos/{id}`, `GET /api/v1/player-settings/video-channels/{channelHandle}` | mapped | PeerTube's defaults: PieFed keeps no player settings |
| R | `GET /api/v1/accounts/{name}/ratings` | mapped | the person's own votes on videos |
| R | `GET /api/v1/blocklist/status` | mapped | whether the person and the site block accounts and hosts |
| R | `GET /api/v1/users/me/blocklist/accounts`, `POST /api/v1/users/me/blocklist/accounts`, `DELETE /api/v1/users/me/blocklist/accounts/{accountName}` | mapped | the person's account blocks (shared block) |
| R | `GET /api/v1/users/me/blocklist/servers`, `POST /api/v1/users/me/blocklist/servers`, `DELETE /api/v1/users/me/blocklist/servers/{host}` | mapped | the person's instance blocks (shared) |
| R | `POST /api/v1/server/contact` | refused | the contact form is not offered to apps |
| R | `POST /api/v1/server/logs/client` | refused | client logs are not taken |
| R | `GET /api/v1/plugins/{npmName}/public-settings` | 404 | no plugin is installed |
| R | `POST /api/v1/metrics/playback` | accepted, nothing kept | taken and kept nowhere, as views are (W2.2) |
| R | `POST /api/v1/runners/registration-tokens/generate`, `DELETE /api/v1/runners/registration-tokens/{registrationTokenId}`, `GET /api/v1/runners/registration-tokens`, `POST /api/v1/runners/register`, `POST /api/v1/runners/unregister`, `DELETE /api/v1/runners/{runnerId}`, `GET /api/v1/runners`, `POST /api/v1/runners/jobs/request`, `POST /api/v1/runners/jobs/{jobUUID}/accept`, `POST /api/v1/runners/jobs/{jobUUID}/abort`, `POST /api/v1/runners/jobs/{jobUUID}/update`, `POST /api/v1/runners/jobs/{jobUUID}/error`, `POST /api/v1/runners/jobs/{jobUUID}/success`, `POST /api/v1/runners/jobs/{jobUUID}/files/videos/{videoIdOrUUID}/max-quality/audio`, `POST /api/v1/runners/jobs/{jobUUID}/files/videos/{videoIdOrUUID}/max-quality`, `POST /api/v1/runners/jobs/{jobUUID}/files/videos/{videoIdOrUUID}/thumbnails/max-quality`, `POST /api/v1/runners/jobs/{jobUUID}/files/videos/{videoIdOrUUID}/previews/max-quality`, `POST /api/v1/runners/jobs/{jobUUID}/cancel`, `DELETE /api/v1/runners/jobs/{jobUUID}`, `GET /api/v1/runners/jobs` | refused | no remote runners are used |
| R | `GET /api/v1/automatic-tags/policies/accounts/{accountName}/comments`, `GET /api/v1/automatic-tags/accounts/{accountName}/available`, `GET /api/v1/watched-words/accounts/{accountName}/lists`, `GET /api/v1/watched-words/accounts/{accountName}/subscriptions` | empty | no watched words or tag policies are kept |
| R | `PUT /api/v1/automatic-tags/policies/accounts/{accountName}/comments`, `POST /api/v1/watched-words/accounts/{accountName}/lists`, `PUT /api/v1/watched-words/accounts/{accountName}/lists/{listId}`, `DELETE /api/v1/watched-words/accounts/{accountName}/lists/{listId}`, `POST /api/v1/watched-words/accounts/{accountName}/subscriptions`, `DELETE /api/v1/watched-words/accounts/{accountName}/subscriptions/{id}` | refused | no watched words or tag policies are kept |
| R | `POST /api/v1/client-config/update-language`, `POST /api/v1/client-config/update-interface-language` | refused | the interface language is a web setting |
| R | `POST /api/v1/video-channels/{channelHandle}/collaborators/{collaboratorId}/accept`, `POST /api/v1/video-channels/{channelHandle}/collaborators/{collaboratorId}/reject` | 404 | no invitation is pending |
| X | `GET /static/web-videos/{filename}`, `GET /static/web-videos/private/{filename}`, `GET /static/streaming-playlists/hls/{filename}`, `GET /static/streaming-playlists/hls/private/{filename}` | 404 | PeerTube's file paths; a video's files[] names PieFed's own URLs |

### Pixelfed (routes/api.php, v0.15.2)

| Tier | Operations | Answer | Mapping |
|---|---|---|---|
| A | `POST /api/auth/app-code-verify`, `POST /api/auth/onboarding` | refused | in-app sign-up is off; the app sends people to the web |
| A | `POST /api/v1/accounts/update_credentials` | alias | PATCH update_credentials |
| A | `GET /api/v1/tags/{id}/related` | empty | []: no related tags are kept |
| A | `GET /api/v1.1/direct/thread`, `POST /api/v1.1/direct/thread/send`, `DELETE /api/v1.1/direct/thread/message` | mapped | Pixelfed's older chat API over the same chat code as conversations |
| A | `POST /api/v1.2/stories/publish` | mapped (2026-11-30) | S5's upload and publish in one; overlays refused (§4.3) |
| A | `GET /api/v1.2/stories/mention-autocomplete` | mapped | accounts the person follows, by name |
| A | `GET /api/admin/stats`, `GET /api/admin/autospam/list`, `POST /api/admin/autospam/handle`, `GET /api/admin/mod-reports/list`, `POST /api/admin/mod-reports/handle`, `GET /api/admin/config`, `POST /api/admin/config/update`, `GET /api/admin/users/list`, `GET /api/admin/users/get`, `POST /api/admin/users/action`, `GET /api/admin/instances/list`, `GET /api/admin/instances/get` | admin: refused | administration is the web's admin pages |
| R | `GET /api/service/health-check` | mapped | 'OK' |
| R | `GET /api/v0/groups/config`, `POST /api/v0/groups/permission/create`, `POST /api/v0/groups/create`, `POST /api/v0/groups/search/invite/friends/send`, `POST /api/v0/groups/search/invite/friends`, `POST /api/v0/groups/search/global`, `POST /api/v0/groups/search/lac`, `POST /api/v0/groups/search/addrec`, `GET /api/v0/groups/search/getrec`, `GET /api/v0/groups/comments`, `POST /api/v0/groups/comment`, `POST /api/v0/groups/comment/photo`, `POST /api/v0/groups/comment/delete`, `GET /api/v0/groups/discover/popular`, `GET /api/v0/groups/discover/new`, `POST /api/v0/groups/delete`, `POST /api/v0/groups/status/new`, `POST /api/v0/groups/status/delete`, `POST /api/v0/groups/status/like`, `POST /api/v0/groups/status/unlike`, `GET /api/v0/groups/topics/list`, `GET /api/v0/groups/topics/tag`, `GET /api/v0/groups/accounts/{gid}/{pid}`, `GET /api/v0/groups/categories/list`, `GET /api/v0/groups/category/list`, `GET /api/v0/groups/self/recommended/list`, `GET /api/v0/groups/self/list`, `GET /api/v0/groups/media/list`, `GET /api/v0/groups/members/list`, `GET /api/v0/groups/members/requests`, `POST /api/v0/groups/members/request`, `GET /api/v0/groups/members/get`, `GET /api/v0/groups/member/intersect/common`, `GET /api/v0/groups/status`, `POST /api/v0/groups/like`, `POST /api/v0/groups/comment/like`, `POST /api/v0/groups/comment/unlike`, `GET /api/v0/groups/self/feed`, `GET /api/v0/groups/self/notifications`, `GET /api/v0/groups/{id}/user/{pid}/feed`, `GET /api/v0/groups/{id}/feed`, `GET /api/v0/groups/{id}/atabs`, `GET /api/v0/groups/{id}/admin/interactions`, `GET /api/v0/groups/{id}/admin/blocks`, `POST /api/v0/groups/{id}/admin/blocks/add`, `POST /api/v0/groups/{id}/admin/blocks/undo`, `POST /api/v0/groups/{id}/admin/blocks/export`, `GET /api/v0/groups/{id}/reports/list`, `GET /api/v0/groups/{id}/members/interaction-limits`, `POST /api/v0/groups/{id}/invite/check`, `POST /api/v0/groups/{id}/invite/accept`, `POST /api/v0/groups/{id}/invite/decline`, `POST /api/v0/groups/{id}/members/interaction-limits`, `POST /api/v0/groups/{id}/report/action`, `POST /api/v0/groups/{id}/report/create`, `POST /api/v0/groups/{id}/admin/mbs`, `POST /api/v0/groups/{id}/join`, `POST /api/v0/groups/{id}/cjr`, `POST /api/v0/groups/{id}/leave`, `POST /api/v0/groups/{id}/settings`, `GET /api/v0/groups/{id}/likes/{sid}`, `GET /api/v0/groups/{id}` | 404 | as a Pixelfed with groups off |
| R | `POST /api/v1/avatar/update` | mapped | the avatar upload, as update_credentials' avatar |
| R | `GET /api/v1/statuses/{id}/card` | mapped | the status's card, or {} |
| R | `GET /api/v1/discover/posts` | alias | discover/posts/trending |
| R | `GET /api/v1/admin/domain_blocks`, `POST /api/v1/admin/domain_blocks`, `GET /api/v1/admin/domain_blocks/{id}`, `PUT /api/v1/admin/domain_blocks/{id}`, `DELETE /api/v1/admin/domain_blocks/{id}` | admin: refused | instance bans are the admin pages |
| R | `GET /api/v2/streaming/config` | mapped | streaming off |
| R | `GET /api/v1.1/accounts/timelines/home`, `GET /api/pixelfed/v1/accounts/timelines/home` | alias | home timeline, Pixelfed statuses |
| R | `GET /api/v1.1/accounts/{id}/posts`, `GET /api/pixelfed/v1/accounts/{id}/posts` | alias | an account's statuses, Pixelfed statuses |
| S | `POST /api/v1.1/accounts/change-password`, `POST /api/pixelfed/v1/accounts/change-password` | served (R1) | re-authenticated: §11.5 |
| R | `GET /api/v1.1/accounts/login-activity`, `GET /api/pixelfed/v1/accounts/login-activity` | empty | no record of each login is kept |
| R | `GET /api/v1.1/accounts/two-factor`, `GET /api/pixelfed/v1/accounts/two-factor` | mapped | whether two-factor login is on |
| R | `GET /api/v1.1/accounts/emails-from-pixelfed`, `GET /api/pixelfed/v1/accounts/emails-from-pixelfed` | empty | no record of mail sent is kept |
| R | `GET /api/v1.1/accounts/apps-and-applications`, `POST /api/v1.1/accounts/apps-and-applications/{id}/revoke`, `GET /api/pixelfed/v1/accounts/apps-and-applications` | mapped | the person's authorised apps; revoke as the settings page |
| R | `GET /api/v1.1/collections/accounts/{id}`, `GET /api/pixelfed/v1/collections/accounts/{id}`, `GET /api/pixelfed/v1/collections/self` | empty | no collections |
| R | `GET /api/v1.1/collections/items/{id}`, `GET /api/v1.1/collections/view/{id}`, `POST /api/v1.1/collections/update/{id}`, `DELETE /api/v1.1/collections/delete/{id}`, `POST /api/v1.1/collections/remove`, `GET /api/pixelfed/v1/collections/items/{id}`, `GET /api/pixelfed/v1/collections/view/{id}`, `POST /api/pixelfed/v1/collections/update/{id}`, `DELETE /api/pixelfed/v1/collections/delete/{id}`, `POST /api/pixelfed/v1/collections/remove` | 404 | no collection exists |
| R | `POST /api/v1.1/collections/add`, `POST /api/pixelfed/v1/collections/add` | refused | no collections |
| R | `POST /api/v1.1/direct/thread/mute`, `POST /api/v1.1/direct/thread/unmute`, `POST /api/v1.1/direct/thread/media`, `POST /api/v1.1/direct/thread/read`, `GET /api/pixelfed/v1/direct/thread`, `POST /api/pixelfed/v1/direct/thread/send`, `DELETE /api/pixelfed/v1/direct/thread/message`, `POST /api/pixelfed/v1/direct/thread/mute`, `POST /api/pixelfed/v1/direct/thread/unmute`, `POST /api/pixelfed/v1/direct/thread/media`, `POST /api/pixelfed/v1/direct/thread/read` | mapped | Pixelfed's older chat API over the same chat code as conversations |
| R | `POST /api/v1.1/archive/add/{id}`, `POST /api/pixelfed/v1/archive/add/{id}` | refused | no archive |
| R | `POST /api/v1.1/archive/remove/{id}`, `POST /api/pixelfed/v1/archive/remove/{id}` | 404 | not archived |
| R | `GET /api/v1.1/archive/list`, `GET /api/pixelfed/v1/archive/list` | empty | nothing is archived |
| R | `GET /api/v1.1/places/posts/{id}/{slug}`, `GET /api/pixelfed/v1/places/posts/{id}/{slug}` | 404 | no places are kept |
| R | `GET /api/v1.1/stories/carousel`, `GET /api/pixelfed/v1/stories/carousel` | alias | v1.2 carousel |
| R | `GET /api/v1.1/compose/search/location`, `GET /api/pixelfed/v1/compose/search/location` | empty | [] |
| R | `GET /api/v1.1/directory/listing`, `GET /api/pixelfed/v1/directory/listing` | 404 | pixelfed.org's server-directory listing: no submission key is set up here |
| R | `GET /api/v1.1/auth/iarpfc`, `POST /api/v1.1/auth/iar`, `POST /api/v1.1/auth/iarc`, `GET /api/v1.1/auth/iarer`, `POST /api/v1.1/auth/invite/admin/verify`, `POST /api/v1.1/auth/invite/admin/uc`, `POST /api/v1.1/auth/invite/admin/ec` | refused | in-app registration and admin invites are off |
| R | `POST /api/v1.1/status/create` | alias | POST /api/v1/statuses |
| R | `GET /api/v2.1/account/timeline/settings` | mapped | the defaults PieFed's timelines follow |
| R | `POST /api/v2.1/account/timeline/settings` | refused | unless it asks for those defaults |
| S | `POST /api/v2.1/account/remove/permanent` | served (R1) | re-authenticated: §11.5 |
| R | `POST /api/admin/moderate/post/{id}`, `GET /api/admin/supported`, `POST /api/admin/instances/moderate`, `POST /api/admin/instances/refresh-stats`, `GET /api/admin/instance/stats`, `GET /api/admin/posts/list`, `GET /api/admin/posts/get`, `GET /api/admin/profiles/list`, `GET /api/admin/profiles/get`, `POST /api/admin/profiles/moderate` | admin: refused | administration is the web's admin pages |
| R | `GET /api/landing/v1/directory` | mapped | the people who opted into the directory |
| R | `POST /api/pixelfed/v1/report`, `DELETE /api/pixelfed/v1/accounts/avatar`, `GET /api/pixelfed/v1/compose/settings`, `POST /api/pixelfed/v1/direct/lookup`, `GET /api/pixelfed/v1/discover/accounts/popular`, `GET /api/pixelfed/v1/discover/posts/trending`, `GET /api/pixelfed/v1/discover/posts/hashtags`, `POST /api/pixelfed/v1/stories/add`, `POST /api/pixelfed/v1/stories/publish`, `POST /api/pixelfed/v1/stories/seen`, `POST /api/pixelfed/v1/stories/self-expire/{id}`, `POST /api/pixelfed/v1/stories/comment`, `GET /api/pixelfed/v1/stories/viewers` | alias |  |
| R | `GET /api/pixelfed/v1/web/settings`, `POST /api/pixelfed/v1/web/settings` | mapped | GET defaults; POST refused |
| R | `POST /api/pixelfed/v1/app/settings` | refused | app settings are not kept |
| X | `POST /f/inbox`, `POST /users/{username}/inbox`, `GET /users/{username}/followers_synchronization`, `GET /f/block_sync`, `GET /i/actor`, `POST /i/actor/inbox`, `GET /i/actor/outbox`, `GET /stories/{username}/{id}`, `GET /storage/m/_v2/{pid}/{mhash}/{uhash}/{f}` | 404 | federation and storage paths of Pixelfed's own; PieFed federates at its own |

## 11. Administration and in-app behaviours (2026-11-30, `feat/admin-inapp`)

The owner's instructions of 2026-11-30 revised O4 and O5: serve an admin endpoint wherever PieFed's web admin page does
the same, and make each in-app behaviour work wherever PieFed has the capability.

### 11.1 The rule every admin endpoint follows

- A token reaches administration only with Mastodon's admin scopes, granted to a person holding the role an admin maps
  them to and reaching no further than that role's permissions the person holds (`app.oauth_server.admin_scopes`,
  ruling 2026-11-09). PeerTube's and Pixelfed's apps use the same tokens; PeerTube's own password grant asks for no
  scope, so the local client's tokens never reach administration (O12).
- Each route then asks the permission its web page asks, on the row acted on (its home domain, RBAC), and writes
  through that page's code, moved into shared functions both call: `app.shared.admin` (the users page's list, the
  reports queue's list, the federation page's lists), `app.shared.registration` (the registration queue's approve and
  deny, which the queue, its bulk actions, alpha, Lemmy and the apps call), `app.permissions.ban_refusal` and
  `unban_refusal` (the profile's ban and unban rules), `app.shared.report` (resolve, ignore).
- A list shows what the web's admin page shows the person: their domains only, nothing hidden here. A report filed by
  an account hidden here stays listed with its reporter named as nobody (the web's `reporter_link`). An id filter
  naming a hidden account lists nothing, as one naming nobody (`app.shared.admin.account_named`). Personal data (an
  e-mail, an application's answer, an address) only to someone the web shows it to, for that person.

### 11.2 PeerTube (`app/peertube/admin.py`)

| Operation | Served as | Permission |
|---|---|---|
| `GET /users`, `GET /users/{id}` | the admin users page's list (local accounts), search, `blocked`, sort | 'administer all users' |
| `DELETE /users/{id}` | the users page's delete; never the first account | 'administer all users' (RB6) |
| `POST /users/{id}/block`, `/unblock` | the profile's ban (content kept) and unban | 'ban users'/'manage users'; unban 'ban users' |
| `GET /users/registrations`, `POST .../{id}/accept`, `/reject` | the registration queue; a rejection removes the account | 'approve registrations' |
| `GET /abuses`, `PUT /abuses/{id}` | the reports queue; Accepted resolves, Rejected ignores, Pending refused | 'administer all users' |
| `GET/POST /server/blocklist/servers`, `DELETE .../{host}` | the federation page's blocklist | 'change instance settings' |

Built since (owner instruction 2026-11-30, `feat/api-gaps`):

| Operation | Served as | Permission |
|---|---|---|
| `POST /users` | the add user page (AddUserForm's rules, `app.shared.admin.fill_new_account`/`save_new_account`), on this storefront's domain; role User only, unlimited quotas only | 'administer all users' on the domain |
| `PUT /users/{id}` | the edit page's "Email address is verified"; an address, role or quota change refused | 'administer all users', RB6 |
| `DELETE /users/registrations/{id}` | a decided application's record removed; a waiting one 409 (it would sign in unapproved) | 'approve registrations' |
| `PUT /abuses/{id}` state Pending | the queue's Reopen of a closed report | 'administer all users' |
| `DELETE /abuses/{id}` | the queue's Delete: the report kept as evidence (`report.deleted_at`, `deleted_by`), out of every read but the queue's Deleted filter | instance-wide 'administer all users' |
| `GET/POST /server/blocklist/accounts`, `DELETE .../{accountName}` | the profile's ban and unban of the account named (`name` or `name@host`, looked up here, never fetched) | 'ban users', the ban page's rule |

No admin report write (resolve, ignore, reopen, take on, delete; web and every API) acts on a report about the person
or about an account they may not act on (`app.shared.report.admin_refusal`, RB6).

Still refused: blocklist subscriptions, the video blacklist, jobs, logs, config, instance images, plugins, runners,
redundancy, server watched words and automatic tags, debug (not built in this step: §13).

### 11.3 Mastodon

Mastodon's admin API is mapped in spec 2026-11-07-mastodon-client-api-design §8.4.

### 11.4 Pixelfed (`app/mastodon/pixelfed_admin.py`, `feat/pixelfed-admin`)

Pixelfed's app (pixelfed-rn v2.0.1) opens its admin screens to an account whose extended account (`verify_credentials`
with `_pe=1`) says `is_admin`: here, a token that reaches the admin API at all (the admin scopes, held by a person in
the role they map to). It calls `stats`, `mod-reports/list` and `handle`, `autospam/list` and `handle`, `users/list`,
`get` and `action`, `instances/list` and `get`, and `config` and `config/update`. Pixelfed (v0.15.2) answers anyone
who is no admin, or a token without `admin:read` or `admin:write`, 404; so do these routes, for a token without the
admin scopes, a person outside the role, and a person whose role lacks the page's permission alike. Ids come in the
query string or the body, never the path, so each is looked up through what the page lists the person (no new
`app/hidden_routes.py` argument): an id hidden here, out of their reach or held by nobody answers the same 404.

| Endpoint | Served as | Permission |
|---|---|---|
| `GET supported` | `{"supported": true}` | any of the role's |
| `GET stats` | open reports and the month's (the queue), local accounts and all accounts (the users page), instances (the instances page), each 0 where the person may not see the page; posts as NodeInfo publishes them; contact and autospam 0 (PieFed has neither) | each page's |
| `GET mod-reports/list` | the queue's open reports of a profile or a status, newest first, six a page by `page` (clamped); reporter hidden here left out, as Pixelfed has a report with none | 'administer all users' |
| `POST mod-reports/handle` | `ignore` is the queue's ignore (`app.shared.report.ignore_report`) of an open report; `cw`, `unlist` 422; any other action 403 (Pixelfed's) | 'administer all users' |
| `GET users/list`, `users/get` | the users page's local accounts, `q`, `sort`, ten a page by `cursor` (a position); AdminUser; `get`'s meta counts the queue's reports about the account | 'administer all users' |
| `POST users/action` | `delete` is the users page's delete (never the first account, RB6: 400 "Cannot moderate admin accounts"); `unlisted`, `cw`, `no_autolink`, `refresh_stats`, `verify_email` 422 | 'administer all users' |
| `GET profiles/list`, `profiles/get` | every account the users page lists, remote too, none banned (Pixelfed lists no suspended profile), twenty a page | 'administer all users' |
| `POST profiles/moderate` | 422: PieFed has none of Pixelfed's limits on a profile | 'administer all users' |
| `GET instances/list`, `instances/get` | the instances page, none hidden on this storefront (`hidden_instance_ids`), `q`, `filter` (`banned`: the federation page's blocklist; `unlisted`, `auto_cw`: none), `sort_by` (`id`, `domain`; the counts PieFed keeps none of, so by them every row is alike and they come by id), ten a page | 'change instance settings' |
| `POST instances/moderate` | `banned` true or false is the federation page's blocklist (`block_instance`, `unblock_instance`); a domain of this site 422; `unlisted`, `auto_cw` 422 | 'change instance settings' |
| `GET autospam/list`, `POST autospam/handle` | none is ever held: `[]`, and any entry 404 (Pixelfed's `findOrFail`) | 'administer all users' |
| `GET config`, `POST config/update` | 400, as a Pixelfed with its config cache off answers: PieFed is configured on its admin pages | 'change instance settings' |

Personal data follows `app.shared.admin.shows_email` and `shows_address`, which Mastodon's admin account entity now asks
too: an AdminUser's `email`, `email_verified_at` and `two_factor_enabled` only to whoever administers the account on its
home domain, `app_register_ip` only to whoever may see account details there; otherwise blank (`''`, null, false).
Every list carries the per-domain clause of its page; the only text filters are a name and an instance's domain.

Still refused (403, `app.mastodon.pixelfed_more`): `posts/list`, `posts/get` and `moderate/post/{id}` (no admin page
lists every post; a post's moderation would be the content removal, a candidate for the next step, while its
content-warning, visibility and spammer marks have no PieFed form), `instance/stats` (seven days of sign-ups, posts and
instances, which no admin page shows) and `instances/refresh-stats` (PieFed counts no instance's accounts or posts).

Gates (`feat/pixelfed-admin`, local runner, full suite with branch coverage): 39,081 passed, 6 skipped, no warnings;
one failure, `test_lemmy_v4_account::test_the_password_is_reset_and_changed` (§9.3's token checked in the second its
password changed), which passes alone. Every added line and branch covered (`check_changed_line_coverage.py`); all 305
floors met, `app/mastodon/pixelfed_admin.py` at 100; `ruff check .` clean; 17 new `routes_mastodon` seeds, one per
route, replaying within the oracle; `KEPT` unchanged at 84.

`POST /api/v1.2/stories/publish` is served: pixelfed-rn's one-request story is S5's upload (the media upload) and
publish (a post of the photo to the author's microblog with no words) in one. Text drawn over the photo (`overlays`) is
refused (422) rather than dropped.

Change-password and `account/remove/permanent` are served since ruling R1 (§11.5); as first built they were refused
by O13.

### 11.5 Account security (O5 revised; ruling R1; `app/shared/account.py`)

The password change, the account deletion and two-factor setup moved out of Lemmy's module into
`app.shared.account`, which Lemmy v3 and v4, PeerTube and Pixelfed call.

**Ruling R1 (2026-11-30)** replaced O13's local-client-only rule: any OAuth client, Mastodon's and Pixelfed's apps
included, may change the password, turn two-factor login on or off, or delete the account, but only by a request that
re-authenticates. A token alone is never enough. One function asks it, `app.shared.account.reauthenticate`:

1. the current password (one bucket per address, `PASSWORD_LIMIT` 20 an hour, whichever API asks; a deletion has a
   bucket of its own);
2. on an account with two-factor login, a current code from its secret (`app.shared.auth.second_factor_refusal`, the
   login's shared bucket of codes, `TOTP_LIMIT`). The code is tried only after a right password, as at the login.

Going over a bucket is the limiter's 429 (it was a 400 on PeerTube's routes before: a bug, §11.8). Turning two-factor
on asks the password when the secret is made and a code from the new secret to switch it on; off asks the password and
a code from the person's own secret; it is refused when it is not on. The first account is never deleted. A new
password ends every token, the asking app's too (O15).

| Protocol | Endpoint | Password field | Code field | Refusal |
|---|---|---|---|---|
| PeerTube | `PUT /users/me` with `password` | `currentPassword` | header `x-peertube-otp` (its login's), or `otpToken` | 403 problem (400 for a new password too short) |
| PeerTube | `POST /users/{id}/two-factor/request`, `confirm-request` | `currentPassword` | `otpToken` from the new secret | 403 problem |
| PeerTube | `POST /users/{id}/two-factor/disable` | `currentPassword` | `x-peertube-otp` or `otpToken` | 403 problem |
| PeerTube | `DELETE /users/me` | `currentPassword` | `x-peertube-otp` or `otpToken` | deleted (204, §14.7); PeerTube's own form, which sends no password, refused (403) |
| Pixelfed | `POST /api/v1.1/accounts/change-password` (and `/api/pixelfed/v1/...`) | `current_password` (`new_password`, `confirm_password`) | `code` | 422, Laravel's validation shape (`message`, `errors`) |
| Pixelfed | `POST /api/v2.1/account/remove/permanent` | `current_password` | `code` | 422; 403 without `write` and `security:write` |
| Lemmy v3/v4 | `user/change_password`, `account/auth/change_password` | `old_password` | `totp_2fa_token` (its login's) | 400 (v4: 401 for `incorrect_login`), Lemmy's codes |
| Lemmy v3/v4 | `user/delete_account`, `DELETE /account` | `password` | `totp_2fa_token` | as above |
| Lemmy v3/v4 | `totp/generate`, `totp/update` (`totp/edit`) | none | — | refused: `couldnt_generate_totp`, `couldnt_update_user` |
| Mastodon | — | | | Mastodon's client API has no password, two-factor or deletion endpoint; nothing to serve |

Pixelfed's and Lemmy's forms carry no code field. The names above are each protocol's own word for a second factor
(Pixelfed's two-factor step's `code`, Lemmy's login's `totp_2fa_token`), read when sent; an app that sends none gets
the "code required" refusal on an account with two-factor login, whose owner changes these on the web (conservative
choice, §11.7 O25). Pixelfed's `revoke_other_sessions` is read as always true (O15). Pixelfed refuses an admin's
deletion; PieFed's rule (the first account only) is kept, as on the web.

### 11.6 New-feature candidates (no PieFed home; not built)

- **Mastodon featured tags, endorsements**: built (ruling R7, §12.5), kept local.
- **Mastodon `remove_from_followers`**: built (ruling R3, §12.1).
- **Mastodon conversation mute**: built (ruling R4, §12.2).
- **Mastodon tag follow**: built (ruling R7, §12.5).
- **Pixelfed collections, places, archive**: named photo sets (a collection table with ordered items), geotags (a
  place table and post location), hiding one's own post from the profile without deleting it (a post flag every read
  honours).
- **Pixelfed timeline, web and app settings**: per-user settings rows for Pixelfed's own options.
- **PeerTube player settings, video stats**: per-video player options; view counting (W2.1 counts none).
- **Notification settings (PeerTube `PUT users/me/notification-settings`)**: mapped (ruling R6, §12.4).
- **Pixelfed in-app sign-up (O6)**: built (ruling R5, §12.3).

### 11.7 Decisions for the owner

- **O12.** PeerTube's local client never holds admin scopes, so PeerTube administration needs a token from an app
  registered with the admin scopes (Mastodon's registration and authorization code flow).
- **O13.** (Replaced by ruling R1, §11.5.) Account security (password, two-factor, deletion) through an app only for
  this instance's local OAuth client (security review 2026-11-30).
- **O14.** Turning two-factor off from an app asks the password and a current code. Fixed for the web by ruling R2
  (2026-11-30): `app.user.passkeys.user_totp_delete` is a page (GET) whose form (POST, CSRF) asks the current password
  and a current code, through the apps' rule (`app.shared.account.totp_secret_removed`, which calls `reauthenticate`
  and shares its buckets); the Security page's link opens it instead of posting at once. Another's secret is 404. An
  account with no password (one that signs in only by a connected account) cannot remove a second factor on the web
  until it sets one by the reset link: the conservative reading of "requires the current password".
- **O15.** A password change ends every token, the app's own too, as on the web.
- **O16.** Mastodon's DELETE of an account requires it suspended first, as Mastodon's does; PeerTube's DELETE follows
  the users page (no suspension first).
- **O17.** A Mastodon block's comment is the federation page's one reason, shown as public; a private comment is
  refused, as is any severity but `suspend`.
- **O18.** Report reopening and assignment, account disable/silence/sensitive and warnings are refused: PieFed has none.
- **O19.** A Mastodon report about a community (no account to name) is not listed in Mastodon's admin reports.
- **O20.** Pixelfed's admin API answers 404 to anyone it does not serve (Pixelfed's own answer), not Mastodon's 403.
- **O21.** Pixelfed's app shows its admin screens when `is_admin` is true in the person's own extended account; it is
  true when the token reaches the admin API at all, whatever the role's permissions, so a narrow role sees screens
  whose lists answer 404. Other accounts carry no `is_admin` (Pixelfed badges admins publicly; PieFed does not).
- **O22.** PieFed keeps no time an address was checked: an AdminUser's `email_verified_at` is the account's creation
  time when it was checked, null when not.
- **O23.** Instance unlisting is not mapped onto PieFed's silencing: silencing hides an instance's new communities from
  All and Popular, while Pixelfed's unlisting takes its posts off the timelines. Mapping it would move the instance
  edit page's silencing write into a shared function first.
- **O24.** Reports about a conversation or a community have no Pixelfed form and are not listed, counted or handled
  there (as O19).
- **O25.** (R1, conservative.) A code is read under each protocol's own second-factor name where its form has no code
  field (Pixelfed `code`, Lemmy `totp_2fa_token`, PeerTube's `x-peertube-otp` header); without one a two-factor
  account's request is refused, not let through on the password alone.
- **O26.** (R1, conservative.) Lemmy's `totp/generate` and `totp/update`/`edit` are now refused: they carry no password,
  so serving them would let a token alone change two-factor login. Lemmy's apps set it up on the web.

Found while mapping it (not fixed; Pixelfed's app, v2.0.1): the reports screen's actions never reach the server, as
the mutation reads an undeclared `account`; were it fixed, a profile report's actions would post the report's id to
`users/action` as an account id. The server cannot tell the two apart, so `users/action` takes an account id, as
Pixelfed does.

### 11.8 Bugs found and fixed (`feat/inapp-features`)

- PeerTube's account-security routes caught every exception, the limiter's 429 too, and answered it as a 400 "not
  right": a client over the bucket was told its password or code was wrong. The 429 now passes through (R1's tests
  `test_codes_share_the_logins_bucket`, `test_password_guesses_share_one_bucket_across_the_apis`).
- A password change ended a JWT (alpha's, Lemmy's) only if it was issued in an earlier whole second: `iat` is whole
  seconds and the stamp was cut to them, so a token issued earlier in the second of the change kept working, and
  which of two tokens a change ended depended on where a second boundary fell (the intermittent
  `test_lemmy_v4_account::test_the_password_is_reset_and_changed`, which used the pre-reset token after the reset and
  passed only when both fell in one second). A JWT now also carries `iat_us`, its issue time to the microsecond, and
  `authorise_api_user` compares that with the stamp (read as UTC, which `utcnow` writes): every token issued before
  the change ends, none after it does (O15 exactly). A token from before `iat_us` is still compared in whole seconds.
  OAuth tokens compared their stored `created_at` already. The test now logs in again after the reset.
- Test isolation: a two-factor secret waiting for its first code is kept in Redis by user id, and a sign-up code by
  address; the suite resets ids from test to test but not Redis, so a later test's account of the same id found a
  secret an earlier test had left (`test_turning_two_factor_on_needs_a_secret_waiting` failed after the PeerTube
  two-factor tests). `tests/conftest.py`'s `db_session` now clears those keys with the vote and honeypot ones;
  `test_a_secret_left_waiting_by_an_earlier_test_is_gone` reproduces it in order.
- `/admin/instances` listed a local-only domain's instance row on every other domain, to admins, linking an edit page
  the hidden routes' gate answers 404; F6 (spec 2026-11-20-multitenant-domain-config MT4) keeps it invisible off its
  own domain, to admins too, as Pixelfed's admin instances list does. It now filters with `hidden_instance_ids`
  (`tests/test_instance_visible_here.py`, whose C2-era test had pinned the old list).

## 12. In-app features (rulings R3 to R7, 2026-11-30, `feat/inapp-features`)

### 12.1 Remove a follower (R3)

`app.shared.user.remove_follower(user, follower_id)`: the follower's follow of `user` goes, accepted or still asked
(a refused one is left as it is). A local follower's own follow row goes with the counts it carried, and their pending
local request with it, as their unfollow would take them. A remote follower's inward row goes and its server gets a
Reject of the Follow, the activity a refused request sends (`_answer_follow`, now shared with
`answer_follow_request`); a Bluesky follower gets none, as no answer is asked there. The follower is looked up with
`found_here`: one hidden here, oneself, or nobody removes nothing.

- Mastodon `POST /api/v1/accounts/:id/remove_from_followers` (`write:follows`): the Relationship, whether or not they
  followed (Mastodon's answer); an account nobody holds, or one hidden here, 404.
- Web: the profile's followers tab shows its owner a "Remove" beside each follower, a POST with CSRF to
  `/user/follower/<id>/remove`, which redirects back to the profile.

### 12.2 Conversation (thread) mute (R4)

A new table, `thread_mute` (`user_id`, `post_id`, `created_at`; primary key the pair; both foreign keys cascade on
delete, so a purged post or a deleted account takes its mutes with it), model `ThreadMute`, migration `bdd8ca197bc6`
(chained from `c4a9e2f7b6d1`, a new table only: nothing existing changes). `app.shared.post.mute_thread(user_id, post,
muted)` mutes or unmutes; twice is once. A thread is a post with every reply under it: muting from a reply mutes its
post's thread, as Mastodon mutes a reply's whole conversation.

**Every notification of a reply in the thread asks it** (`ThreadMute.muted`, or `_thread_unmuted` for a list):

| Path | Where | Subtype |
|---|---|---|
| A top-level reply to a post one follows (the author follows their own) | `app.activitypub.util.notify_about_post_reply` | `top_level_comment_on_followed_post` |
| A reply to a comment one follows (the author follows their own) | the same, nested arm | `new_reply_on_followed_comment` |
| A mention in a reply that arrives | `app.activitypub.util.create_post_reply` | `comment_mention` |
| A mention added by an edit that arrives | `app.activitypub.util.update_post_reply_from_activity` | `comment_mention` |
| A mention in a reply made here (web, every API) | `app.shared.tasks.notes.send_reply` | `comment_mention` |

Local and remote replies both reach `notify_about_post_reply` through `PostReply.new`. Not muted, as not replies'
notifications: the post's own mentions (`post_mention`), votes, reports and moderation notices, and `answer_chosen`
(a moderator's choice of one's reply as the answer, about one's own comment rather than a reply to anyone).

Served by:

- Mastodon `POST /api/v1/statuses/:id/mute`, `unmute` (`write:mutes`): the Status, its `muted` now true or false.
  Status `muted` is the viewer's mute of the status's thread, on every status. Mastodon's rule that one must have taken
  part in the conversation is not applied: a mute only takes notifications away. (Relationship has no `muted`; its
  `muting` is an account's mute, unchanged.) Pixelfed's apps use the same paths.
- Lemmy v4 `PUT /post/notifications` with `mode: mute` (refused `not_supported` before); `all_comments` and
  `replies_and_mentions` lift a mute as well as set the subscription (an unmute alone succeeds even if the subscription
  was as asked). PostActions `notifications` reads `mute` for a muted thread. Lemmy v3 and PeerTube have no form of
  it.
- Web: "Mute thread" / "Unmute thread", a POST with CSRF beside the post page's replies bell (htmx swaps it in place;
  without htmx it goes back to the post). A post the person cannot see, deleted, or nobody's: 404.

### 12.3 Pixelfed's in-app sign-up (R5; O6 revised)

Pixelfed v0.15.2's code flow (`AppRegisterController`), with PieFed's own mail:

1. The app opens `/i/app-email-verify` (or `/i/app-email-resend?email=`) in a browser (`app.main.app_signup`). The page
   asks the address, the application's answer where the site asks one, and the captcha the web form asks (the image;
   with the proof-of-work chosen the flow is not offered, its step being the web form's own), with the web form's
   honeypot. A code is mailed (`app.shared.signup_code.send_code`, through `app.email.send_email`, the mailer every
   message uses; templates `email/signup_code.*`). Pixelfed then redirects to `pixelfed://verifyEmail?status&email&
   expires_in`; this site redirects only to its own pages, so the page shows that link and the person follows it. Only
   that fixed address: none is taken from the request (Pixelfed's `redirect_uri`), so nothing can make it an open
   redirect. A filled honeypot sends nothing and the answer does not say so.
2. `POST /api/auth/app-code-verify` (`email`, `verify_code`): `{"status": "success"}` or `"error"`; 429 once the
   attempts are used up.
3. `POST /api/auth/onboarding` (`email`, `verify_code`, `username`, `name`, `password`; `client_id`, `client_secret`,
   `scope` from an app with a client): the code is checked again, then `register_user_from_api` makes the account under
   the web form's rules (its name, address, password, reserved and blocked names, country and IP bans, the
   application, the referral and closed gates), with two new arguments: `address_checked` (the account starts
   verified, as the emailed link would leave it, and no link is mailed) and `captcha_checked` (asked at step 1). The
   code is spent only once an account is made; a refusal of the form (a name taken) leaves it for another try. A
   token is issued only to an account that may sign in now (`register_user_from_api`'s `usable` and
   `tokens.usable_user`: verified, no application waiting, not banned, not awaiting payment). Otherwise the answer is
   Pixelfed's `account_created_token_failed`. With a client, its secret is checked (401 `invalid_client`) and the
   scopes asked must be known, not admin scopes, and within what the client registered (422 `invalid_scope`); without
   one (Pixelfed's older path) a client of the person's own is registered and its id and secret answered once.

The code: six digits from `secrets`, kept in Redis only as an HMAC-SHA256 of address and code under the app's secret
key, for 15 minutes (Pixelfed: 60); compared with `hmac.compare_digest`; every try counts, and the sixth try of a code
(Pixelfed: the eleventh) ends it. A new code ends the old one.

| Limit | Here | The web form's | Pixelfed's |
|---|---|---|---|
| Codes per address | 5 a day | — | 5 resends |
| Codes per IP | 20 a day, 3 in 5 minutes | 300 a day, 10 in 5 minutes | its `app-signup` throttle |
| Checks per IP (verify and onboarding) | 300 a day, 10 in 5 minutes | the same | its `app-code-verify` throttle |
| Accounts per IP | 300 a day, 10 in 5 minutes | the same | — |

Offered (`signup_code.offered`) only where the web's form takes sign-ups: an Open site, or one that asks an
application with a question set; a domain open to the public (`signup_open_to`); not in referral-code mode (the app
sends no code); never on the onion; and not to someone signed in. Elsewhere every part answers 404, as a Pixelfed with
it switched off, and `GET /api/v2.1/config`'s `signup.mobile_registration` says whether it is offered. A private
instance offers it as it offers its sign-up page (the login gate's open list). An address that already has an account
is told so only at step 3, by the web form's own refusal: a code is mailed regardless, so step 1 says nothing of who has
an account.

Still refused (404): the older link sign-up (`iar`, `iarc`, `iarer`). Its pre-flight and admin invites: §14.8.

### 12.4 Notification settings, mapped (R6)

PieFed's real switches, per person: **`email_unread`** (the settings page's "Receive email about missed notifications":
one digest of every unread notification, whatever its kind; Lemmy's `send_notifications_to_email`), and per thing the
bells (`NotificationSubscription`: a community's new posts, a post's or comment's replies, an account's posts, a feed,
a topic), the thread mute (§12.2) and an account mute's `notifications`. Everything else notifies whenever it happens:
mentions, new followers, reports to those who handle them, applications to admins, posts awaiting approval to the
community's moderators. There is no per-kind switch for the web, nor a per-kind one for email.

**PeerTube `notification-settings`** (each event a bitmask: 1 the web, 2 email). Each event is reported as what PieFed
does: the web bit when PieFed makes a notification of that kind, and with it the email bit exactly when `email_unread`
is on (the digest mails every kind). `GET /api/v1/users/me/notification-settings` answers it (PeerTube has only the PUT;
the same object is `users/me`'s `notificationSettings`), and `PUT` takes it:

| PeerTube event | PieFed | Web |
|---|---|---|
| `newCommentOnMyVideo` | a top-level reply to one's post (`top_level_comment_on_followed_post`; the author follows their own post by default) | 1 |
| `commentMention` | `comment_mention`, `post_mention` | 1 |
| `newFollow` | `new_follower` | 1 |
| `abuseAsModerator` | `post_reported`, `comment_reported`, `user_reported`, ... to those who handle them | 1 |
| `videoAutoBlacklistAsModerator` | `new_post_for_approval`: a post held for a community's moderators | 1 |
| `newUserRegistration` | `new_registration_for_approval`: an application, to the admins who approve them | 1 |
| `newVideoFromSubscription` | none for a joined community: only one whose bell is on notifies (`new_post_in_followed_community`), which PeerTube's setting cannot name | 0 |
| `blacklistOnMyVideo`, `myVideoPublished`, `myVideoImportFinished`, `newInstanceFollower`, `autoInstanceFollowing`, `abuseStateChange`, `abuseNewMessage`, `newPeerTubeVersion`, `newPluginVersion`, `myVideoStudioEditionFinished`, `myVideoTranscriptionGenerated` | no such notification | 0 |

A `PUT` changes only what a switch changes: the email bit of the web=1 events, together, which sets `email_unread`.
Refused with 422 (PeerTube's problem shape), changing nothing: a web bit other than PieFed's (no per-kind switch), an
email bit on a web=0 event (nothing is made to email), and email bits that differ between web=1 events (one switch).
A value that is not 0 to 3 is 400. Events not named are left as they are; names PeerTube does not have are ignored.

**Mastodon's notification policy** (`for_not_following`, `for_not_followers`, `for_new_accounts`,
`for_private_mentions`, `for_limited_accounts`: accept, filter into requests, or drop) has no PieFed counterpart:
PieFed filters no notification into a queue and drops none by who sent it. The nearest switch,
`accept_private_messages` (whose chats are accepted, by the sender's server), decides whether a chat arrives at all,
not whether a mention notifies, so it is not mapped. The policy stays as built: every kind `accept`, and a PATCH asking
anything else 422.

**Lemmy v4**: `send_notifications_to_email` is `email_unread` (both versions' settings, already). Its per-community
`community/notifications` and per-post `post/notifications` modes are the bells and the thread mute (§12.2). Lemmy has
no other notification setting.

Conservative choices: `newVideoFromSubscription` is 0 (a joined community does not notify; a belled one does, which no
PeerTube value says); `videoAutoBlacklistAsModerator` is read as PieFed's approval queue; `blacklistOnMyVideo` is 0
(a removal is not a blacklist, §3); the email bit follows the one digest switch for every web=1 event and so can only be
changed for all of them at once.

### 12.5 Followed hashtags, featured hashtags, featured accounts (R7)

Three tables, migration `7427f50bb006` (chained from `bdd8ca197bc6`; new tables only, both foreign keys of each cascading):
`followed_tag` (`user_id`, `tag_id`), `featured_tag` (`id`, `user_id`, `tag_id`, unique pair) and `endorsement` (`id`,
`user_id`, `target_id`, unique pair). PieFed's own `tag` rows (and `post_tag`) are the hashtags: only one PieFed
already knows and an admin has not banned is followed or featured (an unknown or banned name is 404, or 422 for
`featured_tags`' `name`); none is made from a name, so these endpoints cannot fill the tag table. The rules are
`app.shared.featured`'s.

- **Followed tags**: `POST /api/v1/tags/:name/follow`, `unfollow` (`write:follows`; the Tag, `following`),
  `GET /api/v1/followed_tags` (newest tag id first, `limit` clamped to Mastodon's 100 by default and 200 at most,
  `max_id` a position in that order, a Link to the next page). At most 500 per person. **The home timeline** gains a
  third source: the posts carrying any followed tag, listed as the tag timeline lists a tag's posts
  (`app.reads.posts.Listing.tag_ids`: every community the viewer may read, their blocks and filters), less those the
  first source already pages (a followed person's posts their feed carries), so no post comes twice. **PieFed's own
  home** (the web's front page, alpha's and Lemmy's Subscribed) is unchanged: it lists joined communities, and a
  hashtag is not one (the rule that web behaviour stays unchanged). No web UI: following a tag would change nothing
  the web shows.
- **Featured tags**: `GET /api/v1/featured_tags`, `POST` (`name`), `DELETE /:id` (one's own; another's or none 404),
  `GET /featured_tags/suggestions` (the person's most-used hashtags not featured, 10), `GET /accounts/:id/featured_tags`,
  and Mastodon 4.4's `POST /tags/:name/feature`, `unfeature` (`write:accounts`). At most 10 (Mastodon's, which the
  instance's `max_featured_tags` now says). A FeaturedTag's `statuses_count` and `last_status_at` count only what
  anyone may list of the owner's: public, published, outside private communities, and community posts only when the
  owner's profile shows them (spec 2026-11-26-profile-privacy), so the numbers say nothing a profile hides. The Tag's
  `featuring` is the viewer's.
- **Endorsements** (featured accounts): `POST /accounts/:id/endorse` and `unendorse`, aliases `pin`, `unpin`
  (`write:accounts`; the Relationship, `endorsed`), `GET /api/v1/endorsements` (one's own) and
  `GET /accounts/:id/endorsements` (anyone's: a featured account is shown by choice), paged as followers are (account id
  `max_id`, `limit` clamped). Only an account one follows (422 otherwise, and for oneself), at most 100. Mastodon drops an
  endorsement with the follow; here a row whose follow has gone is not shown and not `endorsed` (the unfollow itself, the
  web's, is unchanged). Lists leave out what followers lists leave out: banned, deleted, blocked by the owner, hidden
  here.

**Federation**: built in §14.6 (it was left local here).

## 13. API gaps (owner instruction 2026-11-30, `feat/api-gaps`): what was built, and what is left

Built (spec 2026-11-07 §8.4.1 and §11.2 here): Mastodon's account disable, silence, sensitive and warnings; report
reopen and assignment; IP, e-mail domain and e-mail address blocks (enforced at sign-up, sign-in, session and token);
the dashboard's measures, dimensions, retention and trends (and the public trends, empty before); PeerTube's user add
and edit, registration and report delete (the report kept as evidence), report reopen, and the server's blocked
accounts.

Left for the next step, each still answered as before (refused or empty), in the instruction's order:

- ~~PeerTube: the video blacklist, server watched words and automatic tags, blocklist subscriptions, and read-only
  jobs, logs and config~~: built, §14.
- ~~Pixelfed admin: `posts/list`, `posts/get`, `moderate/post`, `instance/stats`, `instances/refresh-stats`, instance
  unlisting (O23), `profiles/moderate`, `users/action` beyond delete~~: built, §14.5.
- ~~Featured tags and endorsements federated as `featured`/`featuredTags` collections, their web pages, and followed
  hashtags in PieFed's own home feed~~: built, §14.6.
- ~~PeerTube `DELETE /users/me` (re-auth)~~: built, §14.7.
- ~~Pixelfed's older invite sign-up flows and admin invites; sign-up in referral-code mode, with the proof-of-work and
  on the onion~~: mapped where they align, §14.8; the rest recorded there.
- ~~Pixelfed collections, places, archive, and its per-user timeline, web and app settings~~: mapped where they align,
  §14.10; collections and places stay refused there.
- ~~PeerTube view counting and per-video player settings~~: built, §14.11.
- ~~The rest of the specs' refused or empty answers~~: read again, §14.12; three mapped, the rest recorded there.

## 14. API gaps, the next step (owner instruction 2026-12-01, `feat/api-gaps`)

Step 0: migration 6d1a8f4c2e95 no longer imports `app.email_address`; its backfill carries a frozen copy of the
normaliser, held equal to the app's over a varied corpus (`tests/test_migration_frozen_normaliser.py`), and a guard
refuses any migration that imports app code.

### 14.1 The video blacklist: a post hidden from the whole site (`app.shared.site_hidden`)

- **State.** `post.site_hidden_at`, `site_hidden_by`, `site_hidden_reason` (migration c2e8f4a6b9d1). Not a deletion:
  the post stays, is not federated as a Delete, and is shown again from the moderators' list.
- **Who.** 'remove and restore content' on the post's community's domain (RBAC, scoped), and `may_act_on_user` over a
  local author (a scoped moderator never hides an admin's post). Recorded in the modlog as admin-only entries
  (`site_hide_post`, `site_show_post`): the public modlog would name what is hidden.
- **Every read honours it** through the gate each already has: `app.local_only.hidden_here`, its clause and its raw
  SQL answer a hidden post, and every comment of it, as hidden on every storefront to every reader (its author and an
  admin too), and the route gate (`app.hidden_routes`) answers its id as one nobody holds even where nothing else is
  hidden. So the web (post page, lists, feeds, search, the instance's stickies, whose cache is dropped), alpha,
  Lemmy, Mastodon (REST and streaming, which reuses `readable`), PeerTube and Pixelfed leave it out
  (`tests/test_site_hidden.py`, `tests/test_mastodon_streaming_visibility.py`).
- **Web.** The post's moderation menu offers "Hide from the whole site" (with a reason); Admin > Moderation > Hidden
  posts lists them per domain and shows one again.
- **PeerTube.** `GET /videos/blacklist` (search, sort, `type=2` empty: nothing is blocked automatically), `POST`,
  `PUT`, `DELETE /videos/{id}/blacklist`. `unfederate` is accepted and does nothing; the entity says
  `unfederated: false`.

### 14.2 Server watched words and automatic tags (`app.shared.watched_words`)

- Lists of words (table `watched_word_list`, migration d4b9e1f7a2c3), at most 100 lists of 500 words of 100
  characters, each word stored in one normal form (NFKC, case folded, whitespace collapsed). A text is tagged with a
  list's name when it uses one of its words as a whole word or phrase, and `external-link` when it holds a link.
- Tags only mark content for review; the federation page's blocked phrases, which refuse content, are separate and
  untouched. `GET/PUT automatic-tags/policies/server/videos` answers `autoBlock: []` and refuses a change (no tag hides
  anything).
- Admin > Moderation > Watched words ('manage blocklists'), and PeerTube's `watched-words/server/lists` (CRUD) and
  `automatic-tags/server/available`. PeerTube's comments list (`GET /videos/comments`: the comments on videos of the
  person's domains, with `automaticTags`, and its filters) is served; `autoTagOneOf` looks through the newest 500
  comments the other filters leave, as the tags are computed, not stored. The owner's comment list carries tags too.
- Still refused: watched-word subscriptions (PieFed fetches no remote word lists) and an account's own lists.

### 14.3 Blocklist subscriptions

PeerTube's server blocklist subscriptions are the federation page's defederation subscriptions: another server's list
of the servers it blocks, whose bans this site takes on. The page's write moved to `app.shared.admin`
(`subscription_domain`, `subscribe_defederation`, `unsubscribe_defederation`, `sync_defederation_subscriptions`). The
page now keeps a subscription still listed and its bans until its new list is downloaded (it wiped every subscribed
ban on each save before), names a line that is no server instead of storing it, and stores each domain in the one
normal form. PeerTube: `GET`, `POST {url}` (a domain or an http(s) URL on it; 409 for one held, 400 for this site's
own), `DELETE {id}`. A subscription mutes servers only (`mutedAccountsCount` 0); its last sync is its newest ban.

### 14.4 Jobs, logs, config, plugins (read-only)

- `GET /jobs/{state}`: the Activities page's outgoing deliveries, completed or failed (none waits here); the activity
  is named, not copied. `POST /jobs/pause|resume` and cancel stay refused.
- `GET /server/logs`: the Activities page's entries (a day by default, at most 500, `level=error` the failures).
- `GET /server/audit-logs`: the modlog's admin entries the person may read ('view modlog', per domain).
- `GET /config/custom`: the site profile and registration, read-only; `PUT`/`DELETE` stay refused.
- Plugins: none installed; `GET /plugins` and `/plugins/available` are empty, one named is 404, installing is refused.

Each needs the admin scopes and its web page's permission ('change instance settings' for jobs, logs and config).

A security review of the first build found that a grant scoped to one domain reached the server's watched words,
automatic tags, jobs and logs (all instance-wide); each now asks the permission held instance-wide, and the custom
config asks it of this storefront's domain (`tests/test_peertube_admin_rest.py`, the scoped admin's refusals).

### 14.5 Pixelfed's admin API, the rest (`app/mastodon/pixelfed_admin.py`)

| Endpoint | Served as | Permission |
|---|---|---|
| `GET posts/list` | the posts the content page could list the person (`app.shared.admin.content_posts`: published, open to anyone, none hidden here, their domains' communities), by `q` (a status id, `@name`, words), `filter` (`private` lists none: followers-only posts are their readers' alone), `profile_id`, `sort`, thirty a page by a position cursor | 'administer communities pages' |
| `GET posts/get` | one of them, with the queue's reports about it and its author's limits | the same |
| `POST moderate/post/{id}` | `delete` the moderators' removal (kept as evidence); `cw` toggles the sensitive label through the label form's write (`app.shared.post.apply_post_labels`, which the web's form now calls too); `mark-unlisted` unlists a public post (`unlist_post`); `mark-spammer` silences the author and marks what they post sensitive; `mark-public` and `mark-private` refused (403) | 'remove and restore content' for delete, 'moderate all communities' for the rest, on the post (`may_act_on_content`: never an admin's post); a spammer as the users page ('administer all users') |
| `POST mod-reports/handle` `cw`, `unlist` | the same on the reported post, then the report resolved; a profile's report 422 | as above |
| `POST users/action` | `unlisted` and `cw` toggle silenced and sensitized (`app.shared.account_state`); `verify_email` is the edit page's checkbox (`app.shared.admin.set_verified`), refused while the account's application waits; `no_autolink`, `refresh_stats` 422 | 'administer all users', never on an admin or oneself |
| `POST profiles/moderate` | `unlisted` and `cw` set as above, remote accounts too | the same |
| `instances/*` | `unlisted` is the instance edit page's silencing (O23; its write moved to `app.shared.admin.set_instance_silenced`), needing that page's 'manage remote instances'; `user_count` and `status_count` the accounts and posts held from it, counted on each read; `refresh-stats` answers them afresh | 'change instance settings' |
| `GET instance/stats` | the week before today: local sign-ups the users page lists, local posts the content page lists, instances the instances page lists; each 0 where the page is out of reach | each page's |

Decisions (conservative): nothing widens who may see a post; a moderator does not make a post followers-only; a
spammer's posts keep their visibility (the account states are reversible, a mass change of visibility is not);
checking an address never skips a waiting application; counts sort as before (by id), as sorting by a count read on
each row would need a cursor that is no position.

A security review of this step found that a post's moderation asked its permission of the person alone, so a token
whose role held any one write permission reached it; each action now needs its permission in the token's role too,
`mark-spammer` also the users page's with the author among the profiles in reach, and the post is found through
`content_posts` (`tests/test_pixelfed_admin_posts.py`, the mapped-role and domain-scoped refusals).

### 14.6 Featured hashtags and accounts federated; their web pages; followed hashtags at home (R7 completed)

- **Outbound.** A local person's actor names `featuredTags` (`/u/<name>/featured_tags`, Mastodon's Hashtag objects:
  `name` `#Tag`, `href` this site's tag page) and `endorsements` (`/u/<name>/endorsements`, actor ids), each an
  OrderedCollection served whole (at most 10 and 100), with their terms in the actor's context (`toot:featuredTags`,
  `toot:endorsements`). Refused as the other actor collections (`local_actor_user`: 404 unknown, banned or local-only,
  410 deleted; a browser is redirected to the profile). A banned hashtag is left out, and so is an account banned,
  deleted, local-only or hidden from a logged-out reader (`federating_clause`, `without_hidden_here`).
- **Inbound** (`app.activitypub.featured_collections.read_remote_collections`, called when a remote profile is
  refreshed): each collection URL, and the one `first` page it may name, only on the actor's own origin (scheme, host
  and port); each fetch `fetch_object_capped`'s (size cap, deadline, no redirects); no `next` page; at most as many
  items read as are kept (10 and 100). Nothing named is fetched or made: a hashtag is kept only when PieFed knows it and
  has not banned it, an account only when it is held already (`find_actor_by_url`). A collection the actor no longer
  names clears what was kept; one unreadable, or off the origin, keeps it; a failure is logged and the rest of the
  refresh goes on. A remote person's featured accounts are their server's word (no follow is asked of them here);
  Mastodon's `GET /accounts/:id/featured_tags` and `/endorsements` now answer a remote account's.
- **Web.** The profile shows a "Featured" card (hashtags, linking their pages; accounts, as followers lists leave them:
  none banned, deleted, blocked by the owner or hidden here). A hashtag's page offers Follow / Unfollow and Feature on
  my profile / Remove (`POST /tag/<name>/follow|unfollow|feature|unfeature`, a known unbanned tag, else 404); a
  followed account's profile offers Feature on my profile / Remove (`POST /user/<id>/endorse|unendorse`; the refusals
  flashed).
- **Home feed.** A setting, "Show posts with the hashtags I follow in my home feed" (`user.home_followed_tags`,
  migration e7c3a9d1f5b8, off for everyone), adds the posts carrying a followed, unbanned hashtag to the web home's
  Subscribed tab and its RSS feed (`FOLLOWED_TAG_SQL`, visible to the reader; the RSS twin public only), with every
  filter the tab has. Alpha's and Lemmy's Subscribed are unchanged.

Decisions (conservative): a remote featured hashtag PieFed does not know is dropped, not made (tags are made only from
posts); a remote endorsement of an account not held is dropped, not fetched; the endorsements collection's name is
`endorsements` (`toot:endorsements`), as the instruction named it; no Update of the actor is sent when a person
changes what they feature: other servers see it on their next refresh of the actor.

### 14.7 PeerTube's own account deletion (`DELETE /api/v1/users/me`)

The settings page's deletion (`app.shared.account.delete_account`, as Pixelfed's and Lemmy's), with the `write` scope,
only by a request that re-authenticates (R1): `currentPassword` and, with two-factor login on, a current code
(`x-peertube-otp`, the header PeerTube's login takes, or `otpToken`). 204 once deleted. A request without them, or with
a wrong one, is 403 in PeerTube's problem shape and deletes nothing; the first account is never deleted (403). The
password is counted in the deletion's own bucket, shared with the other APIs.

Decision (conservative): PeerTube's own client sends no password with its deletion, so it is refused rather than
trusted on its token alone (R1 holds for every app).

### 14.8 Pixelfed's sign-up modes mapped onto PieFed's (`app/mastodon/pixelfed_signup.py`)

Pixelfed v0.15.2 has three ways in besides the web: the code sign-up (`app-code-verify`, `onboarding`; R5, §12.3), the
older link sign-up (`iarpfc`, `iar`, `iarer`, `iarc`, in its ApiV1Dot1Controller) and admin invites
(`invite/admin/verify`, `uc`, `ec`; its `re` is not routed, so an invite is spent on the web).

| Pixelfed | Here |
|---|---|
| `GET iarpfc` (`open`: open_registration, `iara`: allow_app_registration) | served: `open` when anyone may sign up on this domain without a code (`public_registration_open`, an application mode included, not referral-code mode); `iara` false |
| `POST iar`, `POST iarc`, `GET iarer` | refused (404), as a Pixelfed with `iara` off |
| admin invites (`instance.admin_invites.enabled`) | PieFed's referral codes: offered only in referral-code mode, on a domain that takes a code (`takes_referral_codes`) |
| `POST invite/admin/verify` (`token`) | a code `referrer_for` accepts now: `{"message": null, "max_uses": <the cap per code, or null>, "sev": false}`; any other token 404 (one answer for none, used up, refused here) |
| `POST invite/admin/uc` (`token`, `username`) | the web form's name rules on this domain (characters, not taken by an account, community or feed): `[]`, else 400 `{"username": [...]}` |
| `POST invite/admin/ec` (`token`, `email`) | the web form's address field and the sign-up blocks (`email_refused`): `[]`, else 400 `{"email": [...]}` |

Limits per IP, as Pixelfed's: 20 in 120 minutes for verify and uc, 10 a day for ec. A signed-in request is refused as
having nothing to sign up, and so is the onion (its sign-up is the web form's, with its proof-of-work and wait). On a
private instance the pre-flight and the invite checks are open, as its register page is.

Decisions (conservative): `ec` does not say whether an account has the address (Pixelfed's does; the code sign-up
here does not either, §12.3), so an address taken is refused only when the account is made; `sev` is false, as every
sign-up here checks the address unless the admin turned that off; the older link sign-up is not offered, since the
code sign-up covers the same app and mails no link a person could forward; sign-up on the onion and with the
proof-of-work stays the web form's own step (§12.3); the in-app code sign-up stays off in referral-code mode, as the
app sends no code with it.

### 14.9 Bug: an applicant's address checked by an admin skipped the registration queue

PeerTube's user edit (`PUT /api/v1/users/{id}`, `emailVerified: true`) set an account up (`finalize_user_setup`, which
also marks its registration notifications read) while its registration application still waited, so the applicant
dropped out of the admins' view of the queue unreviewed. The web's edit page and its bulk "Mark verified" did the same;
only Pixelfed's `users/action verify_email` refused it. It predates this branch's later steps (PeerTube's user edit
came with §13). The check now lives in the one write every admin path takes, `app.shared.admin.set_verified`, which
refuses while `pending_application` holds (`VerifyRefused`): PeerTube answers 409 `conflict`, the edit page keeps the
box unticked and says why, the bulk bar skips the account (`tests/test_peertube_admin_more.py`,
`tests/test_admin_user_administration.py`, `tests/test_admin_bulk.py`). A sign-up's own address check, a payment and
the approval itself still set an account up through their own paths, as before.

### 14.10 Pixelfed's archive, app and web settings; collections and places (`app/mastodon/pixelfed_own.py`)

Pixelfed v0.15.2's `ApiV1Dot1Controller` and `UserAppSettingsController`, mapped where PieFed has the same:

| Pixelfed | Here |
|---|---|
| `POST archive/add/{id}` | the author's own delete (`app.shared.post.delete_post`, the web's Delete), which PieFed keeps restorable; `[200]`, and `[200]` for one archived already. A comment, anyone else's post, one hidden here or from the whole site: 404 |
| `POST archive/remove/{id}` | the author's restore (`restore_post`, the web's Restore); `[200]`, and `[200]` for one not archived. A post its moderators removed is not the author's to restore (D421): 404 |
| `GET archive/list` | the person's own posts they deleted themselves, newest first, ten a page by `cursor` in Laravel's cursor page; read through `app.mastodon.readable.archived_readable` (hidden here, unpublished and private-community refusals hold as for any post) |
| `GET app/settings` | Pixelfed's shape (`id`, `username`, `updated_at` null, `common`): its defaults, but `media.always_show_cw`, which is the NSFW filter's Show (`user.hide_nsfw` 0). It answered `[]` before, which is not Pixelfed's shape for none stored |
| `POST app/settings` | StoreUserAppSettings' rules (Laravel's 422); `always_show_cw` true sets the filter to Show, refused where the law hides NSFW (as the filters page); false turns a Show into Blur, the filter's own "behind a warning", and leaves Hide as it is. Any other setting (the app's own screens, which PieFed keeps none of) is taken and ignored when valid, and answered at Pixelfed's default (§14.13) |
| `GET web/settings` | `{"enable_reblogs": false}`: the home timeline shows no boosts, as the timeline settings already say |
| `POST web/settings` | `field` (`enable_reblogs`, `hide_reblog_banner`) and a boolean `value`, taken and ignored (`[200]`): PieFed keeps neither (§14.13). An unknown field, or a value missing or not a boolean, 422 |

The archive's routes take a status id, as every other Mastodon path does; the route gate (`app.hidden_routes`) knows
the argument as one each view answers itself.

Still refused, with the reason: collections (named, ordered sets of posts: PieFed has no such list; its feeds hold
communities, its bookmarks have no names), places and the location search (no post carries a place).

Decisions (conservative): archiving is a delete that federates (other servers drop their copy, and a restore sends it
again), where Pixelfed's archive only hides it at home: the more private reading, and PieFed's only restorable hiding;
the archive lists every post the person deleted themselves, by any app or the web, as the web's own restore offers
each; no setting PieFed does not keep is stored for an app to read back. (A change to one was refused here at first;
the owner's decision of 2026-12-01, §14.13, takes and ignores it instead.)

### 14.11 PeerTube's views and player settings (`app/shared/views.py`, `app/peertube/player.py`)

- **Counting.** `POST videos/{id}/views` (`currentTime`, PeerTube's `UserViewingVideo`) counts a view
  (`post.view_count`, migration a3f9c1e7d2b4) as PeerTube does with its defaults: once the viewer has watched ten
  seconds (`count_view_after`), or the whole of a shorter video, and then once an hour (`view_expiration`) however often
  the app reports. A `currentTime` that is not a whole number of seconds is 400; a report without one is taken and
  counts nothing, as before. A signed-in viewer's watching still marks the post read.
- **Inflation.** Only a signed-in viewer is counted: nobody signed out writes anything, so no address, rotated or not,
  inflates a count. The author's own viewing is not counted. The window is one Redis key per viewer and video
  (`SET NX EX`), and the count one `UPDATE ... SET view_count = view_count + 1`, so two viewers at once are both
  counted and one viewer's reports are one view.
- **Privacy.** The window's key is a keyed digest (HMAC-SHA-256 under the app's secret key) of the video and the viewer,
  gone when the window ends; nothing names who watched what, and the answer is the same 204 whether a view counted.
  Only the count is stored, and shown as the video's `views`.
- **Shown.** A video's `views`, the `-views` sort (most viewed, then newest), the server's `totalLocalVideoViews`. A
  video's statistics (`stats/overall` and the series) stay zeros and empty: no viewer, time watched, country or day is
  kept, by design, and the count alone is not PeerTube's unique viewers.
- **Player settings.** PieFed's player has one look, so a video's theme is its channel's (`channel-default`) and a
  channel's the instance's (`instance-default`), as `GET` already answered. `PUT` takes that value from the video's
  owner or the channel's moderators (403 for anyone else, 404 for none) and answers PeerTube's settings; any other
  theme PeerTube names is 400, not taken and dropped.

Decisions (conservative): views are counted for signed-in viewers alone (PeerTube also counts signed-out viewers, by
address or `sessionId`, which an inflating client controls); a view is this server's (other servers' counts are not
taken, and none are sent); the web's post page counts none (the instruction named PeerTube's API).

### 14.12 The remaining refused and empty answers

Each API's refused and empty answers were read again against what PieFed now has (this branch built warnings, report
reopening, trends and followed hashtags). Mapped:

| API | Endpoint | Before | Now |
|---|---|---|---|
| Lemmy 1.0 (`/api/v4`) | `post/warn`, `comment/warn` | `not_supported` | the admins' account warning (`app.shared.account_state.warn`, as Mastodon's admin `action` `none` with a text): told to the author and kept on their warnings page, by who administers the author's account (`may_administer`); a community's moderator who is not that gets `not_an_admin`; a remote author, oneself or the first account `not_supported`; a post or comment the person may not read `not_found`. `PostResponse`, `CommentResponse` |
| Lemmy 1.0 | `community/report/resolve` with `resolved: false` | `not_supported` | the queue's Reopen (`app.shared.report.reopen_report`, logged); one open already is answered as it is |
| Pixelfed | `discover/posts/hashtags` (both paths) | `[]` | the week's trending hashtags (`app.reads.trends.tags`, Mastodon's `/api/v1/trends/tags`), twenty, as `TrendingHashtagService` shapes them (`id`, `total` uses, `name` `#Tag`, `hashtag`, `url`) |

Left refused or empty, each with its reason (beyond the tables of §3.4, §4, Mastodon spec §8.3 and Lemmy v4 §7, whose
reasons still hold):

- Lemmy: a site ban with `expires_at` (the web's site ban has no end; `banned_until` is a remote instance's), invites,
  taglines, pending follows, `remove_children`, a report to the admins alone, a resolve's `conclusion`: unchanged, no
  PieFed form. v3 and v4's post and comment report resolve with `resolved: false` were already served (alpha's).
- Pixelfed: `discover/accounts/popular` (PieFed ranks no accounts by followers; its people page lists those who opted
  in, newest first, served as the landing directory), collections and places (§14.10).
- Mastodon: lists as communities (M2), a status pinned to a profile, suggestions, notification requests, collections,
  annual reports, filter statuses, quote revoke and policy, announcement reactions: unchanged, no PieFed form (spec
  2026-11-07 §8.3).
- PeerTube: playlists, captions, live, imports, studio, ownership changes, runners, plugins, instance follows,
  redundancy, password-protected videos, embed privacy, account imports and exports (the web's export is a download
  of its own), client logs, the contact form, `reset-password` (the web's emailed link resets it), and PeerTube's RSS
  feeds (`/feeds/videos.xml` and the like: PieFed's community and person feeds are its own URLs, and mapping PeerTube's
  query of channel and account ids onto them is a feature of its own, not a refusal to lift here).

Decisions (conservative): a Lemmy warning is given only by who may warn on the web (the admins of the author's
account), not by every community moderator, as PieFed's warnings are the admins'; it carries the moderator's words
alone, not a link to the post (`account_warning` names no post); Pixelfed's trending hashtags are open to a reader
signed out, as Mastodon's public trends are here (Pixelfed asks a sign-in).

Found at first, not changed then: alpha's post and comment report resolve wrote no modlog entry and did not lift
an ignore on reopening (below, now fixed).

Fixed (owner instruction 2026-12-01, `feat/settings-report-resolve`): alpha's post, comment and private-message report
resolve, and its conversation report resolve (Lemmy v3 and v4 call the first three), set the report's status directly,
so they wrote no modlog entry, and reopening an ignored report there did not lift the ignore the queue's Ignore put on
its suspect. They now act as the web's queues, through `app.shared.report`:

- **Resolve** (`resolved: true`) is the queue's Resolve (`resolve_report`): the suspect's report counter reset and the
  modlog's "Resolved report" entry written, as the community queue's. A report resolved already is answered as it is
  (no second entry); an ignored one is resolved, as the community queue resolves any.
- **Reopen** (`resolved: false`) is the queue's Reopen (`reopen_report`): an ignored report's suspect has its ignore
  (`reports` -1) lifted, and "Reopened report" is logged. A report still open (new, or escalated to the admins) is
  answered as it is, where alpha set an escalated one back to new.
- **Who.** Alpha's permission gates are unchanged (a post's or comment's: the community's moderators and holders of
  'moderate all communities' that reach it; a message's: 'administer all users' instance-wide). Beside them, the
  hierarchy: a post or comment report goes through `app.shared.report.moderator_refusal`, which the web community
  queue's Resolve and Ignore now ask too (403 there; `not_higher_mod` in the APIs). Nobody acts on a report about
  themselves; an admin's is another admin's alone (D1178); a holder of 'moderate all communities' or 'administer all
  communities' who may act on the suspect's account (`may_act_on_user`, RB6) ranks above every community role;
  otherwise a report about anyone holding a grant (site staff) is above a moderator, and one about a community's owner
  is above its other moderators. A message report
  goes through the admin queue's `admin_refusal` (`not_higher_admin`).

Decisions (conservative): the community queue on the web now refuses a moderator a report about themselves or someone
above them, which it did not before, so web and API cannot drift; alpha's own permission gate ('moderate all
communities') is kept rather than changed to the web queue's ('administer all communities'), since either change
would widen or narrow who reaches a queue; a message report about a conversation an admin is part of is still theirs
to resolve (chat reports name no suspect account, as on the web's admin queue).

### 14.13 Pixelfed's settings PieFed does not keep: taken and ignored (owner decision 2026-12-01)

§14.10 refused (422) any change to a setting PieFed does not keep. The Pixelfed app sends its whole settings object on
every save, so one changed toggle among the app's own screens also refused the NSFW filter's change beside it. The
owner decided:

- **App settings** (`POST app/settings`). A setting PieFed keeps none of (every one but `media.always_show_cw`) is
  accepted and ignored: nothing is stored for it, and the answer, like any later `GET`, shows Pixelfed's default for
  it, so the app sees its change did not hold. `media.always_show_cw` in the same request is still applied, as the NSFW
  filter's Show, refused (422) where the law hides NSFW.
- **Web settings** (`POST web/settings`). `enable_reblogs` and `hide_reblog_banner` are accepted and ignored
  (`[200]`); `GET` still answers `enable_reblogs` false.
- **Still refused (422), as input errors rather than unsupported settings:** a body that is not StoreUserAppSettings'
  shape (no `common` object, a setting missing), a value of the wrong type (a setting that is not a boolean, a
  `theme` outside `light`, `dark`, `system`), and for web settings an unknown `field` or a `value` missing or not a
  boolean.

Decision (conservative): a web setting's `value` must be a boolean (Laravel's boolean words), where Pixelfed casts
any value; a value that is no boolean is a malformed request, not an unsupported setting.
