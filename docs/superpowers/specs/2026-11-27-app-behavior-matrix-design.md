# App behavior matrix

Date: 2026-11-27. Status: framework in place; drivers being written family by family.

## 1. Goal

The client-app harness (`interop/apps/`, spec 2026-11-07) drove each of 21 third-party apps through three steps:
log in, view, post. That shows an app can be used against PieFed at all. It does not tell a member which of the app's
features work here, or which of PieFed's features they can reach through it. The owner asked for:

1. the harness to exercise each app as thoroughly as it can, through the app's own screens (the owner's choice,
   2026-11-27: every feature UI-driven, not replayed at the API level);
2. a record of which app features PieFed does or does not support;
3. a record of which PieFed features each app can or cannot reach;
4. per-app user guides, which a deployment writes from the same record for its help pages.

## 2. Design

### 2.1 The catalog (`interop/apps/features.json`)

- `piefed`: PieFed's user-facing features (communities, comments, votes, boosts, images, polls, events, microblogs,
  followers-only posts, content warnings, quotes, languages, hashtags, flair, feeds, topics, stories, video,
  podcasts, messages, blocks, filters, reports, moderation, push, scheduled posts, wikis, live view, connected
  accounts, themes). Each has a user-facing title and summary.
- `families`: one per kind of app (`lemmy`, `mastodon`, `pixelfed`, `peertube`, `castopod`). Each lists the steps every
  app of that family is driven through, in order: an `id`, a user-facing `title` (what a person does) and `check`
  (what the harness does and confirms), the PieFed features the step reaches, and the earlier steps it `needs`.
  `unreachable` names each PieFed feature that no step of the family reaches, with the reason (the Lemmy API has no
  boosts; stories are Pixelfed's).

Titles, checks and reasons are written for members: a deployment's help pages print them. They name no host.

The gate rejects a catalog in which some PieFed feature is neither reached by a step of a family nor named
unreachable by it, so adding a PieFed feature forces a decision for every family.

### 2.2 Expectations (`interop/apps/matrix.json`)

Each app names its family (`family`, else `platform`) and `expect`: an outcome per step, and `default` for the rest.
Outcomes: `passed`, `failed` (a known bug), `unsupported` (PieFed lacks the API the app uses: a gap to close),
`inapplicable` (the app has no such feature), `untestable` (the harness cannot drive it; the reason says why),
`untested` (no driver yet), and `blocked`, which is derived: a step whose need is not expected to pass is blocked, or
inapplicable when the need is. A derived outcome takes no expectation of its own.

`untested` exists so the matrix can be truthful while drivers are written: a member reading the guide sees "not
tested yet" rather than a claim. It is not a resting state: the owner asked for every step to be driven.

### 2.3 The runner (`interop/apps/steps.py`)

A driver has one method per step, named after the step id. Before every try, `start(step)` puts the app on its first
screen (an Android app started afresh, signed in still), so a step depends on what its needs did, not on where the
last step left the screen; a driver can list steps that continue from the last screen (`CONTINUES`) where the app
offers no other way in. A failed step is tried once more after `recover(step)` (a failed login reinstalls the app),
and the result records `retried`. A step with no method is recorded `untested`. Every step confirms its effect
through PieFed's own API (the comment exists, the vote counts, the follow is there).

Where one of an app's flows does two steps on one screen (Pixelfed's chat sends a message and then shows the answer
and takes a photo), the later step's check runs inside the earlier step's flow and its outcome is kept for it
(`AndroidDriver._within`, `_from`), so each step still has its own outcome.

### 2.4 The behavior matrix (`interop/apps/BEHAVIOR.md`)

`python3 -m interop.apps.report` writes it from `matrix.json` and `features.json` alone: since the gate passes only
when the apps did what `matrix.json` says, the matrix is what they do. Per family: the steps × apps table, the PieFed
features × apps access table, and notes with every non-pass reason. Access is yes (every step that reaches the
feature passes), yes* (those that ran pass; others are untested), partly (some pass, some cannot), no, or untested.
A unit test fails when the committed file is stale. `report.app_report` gives the same per app, for help pages.

### 2.5 Help pages

Out of this repo: a deployment writes its per-app guides from `report.app_report` and its own prose. The catalog's
wording is written to be printed there.

## 3. Work

1. Framework: catalog, gate, runner, report, unit tests, the existing drivers moved onto the steps. Done.
2. Drivers, family by family, through each app's own screens, each step confirmed on PieFed's side: Lemmy web apps,
   Lemmy Android apps, Mastodon apps, Pixelfed apps, PeerTube apps, AntennaPod. Each new step's world (a poll, an
   event, a gallery, an NSFW post, a feed, a topic, flair, a message and a reply waiting for alice, a community alice
   moderates) is seeded in `conftest.py`'s `world`, before the baseline snapshot.
3. Where a step shows PieFed lacks an API an app uses, the driver raises `Unsupported` and the gap is listed for a
   decision (fix in PieFed, or leave documented).

## 4. Findings so far (2026-11-28)

PieFed defects the drivers exposed, each fixed with a test that failed first:

- Pixelfed's app showed an empty profile grid for a member with a page of text posts: `_pe=1` account statuses now
  ask for media alone (`fix(mastodon): Pixelfed's profile grid asks for media alone`).
- The API's community search did not match a local community's own name (`fix(api): a community search matches the
  community's own name`).
- A hashtag's Mastodon timeline left out microblog posts, where most hashtags are written (`fix(mastodon): a tag's
  timeline has the microblog posts carrying it`).
- A community's post listing gave the viewer's subscriptions instead when an app also sent a scope (`Subscribed`), as
  Jerboa does: the community now decides which posts are listed, and the scope still decides their order (a Local or
  Subscribed listing keeps the instance stickies after the community's own).
- Post search never reached a community left off the front page (`show_all` off), so a search found no microblog
  post, in the PieFed API or the Mastodon one.
- A community joined through the API could stay out of the member's joined list for five minutes: the join task
  clears that cached list, but run asynchronously it could do so before the API wrote the membership, and a read in
  between cached the old list. Blorp, which reads its follows from the site endpoint right after joining, kept
  offering Join (`fix(api): a community joined through the API is in the member's joined list at once`).
- The site document's `my_user` (what the reader follows and blocks) came from `user_view`'s ten-minute memo,
  which no join, leave or block clears: it is now built afresh (`fix(api): the site document's my_user is never a
  memo from before a join, leave or block`).
  Summit, which takes its subscriptions from the same list, could not leave a community it had just joined; that was
  first put down to Summit's own cache, and passes since this fix.

Gaps, recorded as `unsupported` and left for the owner to decide on: the Mastodon API's polls on a status, direct
statuses (PieFed's private messages are its chat), reports (`POST /api/v1/reports`), quotes (a status carries no
`quote`, so a quoted post shows as a plain post), and an account's `featured_tags`, without which the Mastodon app's
profile screen fails; keyword filters (the Mastodon API lists none and takes none: POST /api/v1 and /api/v2/filters
answer 405, as PieFed's filters are set on the website); a moderator's removal through the Lemmy v3 API
(`POST /api/v3/post/remove` answers 404, which Jerboa sends; `/api/alpha/post/remove` works); and Pixelfed's report
(`POST /api/v1.1/report`). Each run writes `interop/apps/results/unserved.txt`, every API call PieFed answered 404 or 405 or failed on (5xx;
none so far), and keeps PieFed's whole web log beside it;
besides those, it lists `/api/v1/announcements`, `/conversations`, `/accounts/familiar_followers`,
`/v2/notifications/policy`, `/tags/:name`, `/accounts/search` (Fedilab's people search) and an account's
`following` and `followers`.

The harness itself: alice was user 1, whom PieFed takes for the admin, so the apps showed her an admin's screens. The
seed now makes `admin` first and ages its members a month (a new account may send no private messages).

## 4a. Gaps closed (2026-11-29)

The owner asked for the gaps to be closed once the matrix was complete:

- Reports: Mastodon's POST /api/v1/reports, through the shared report of a post or comment, or a new shared report of
  a person (`report_user`); Pixelfed's report read a post's row id where its app sends the status id, so every report
  from the app was a 404.
- Lemmy v3: a moderator removes, locks and features posts and removes comments (Jerboa's menu).
- Keyword filters: Mastodon's v1 and v2 filters are PieFed's own (`app.mastodon.filters`).
- Polls: a status written with a poll is a poll post; a poll post's status carries its Poll; votes by index.
- Quotes: a quote post's status carries Mastodon 4.5's `quote`, as the web shows it and the API lets the viewer read
  it, and one answer for any quote not shown.
- Direct messages (the owner's choice: a full chat bridge): a direct status is a chat message, a chat message reads
  as a direct status, /api/v1/conversations lists chats (`app.mastodon.chats`).
- The unserved reads: accounts by id, account search, followers and following (as the person's profile setting
  shows them), familiar followers, featured tags, identity proofs, announcements, the notification policy, a hashtag,
  the instance's rules; PeerTube's quota used.
- The harness: Android's connectivity check is answered by the harness, so the emulator's Wi-Fi is validated, not
  "No internet" (AntennaPod's sync had waited on it). AntennaPod's played sync stays untestable: the emulator has no
  audio, so its player records no play.

Left, as not gaps: /api/v4/site (apps probing for Lemmy 1.0's API, falling back to v3) and socket.io (Lemmy's old
realtime channel).

## 5. Status

The last full run (2026-11-29) passes the gate with no problems: of 571 step results, 398 pass,
29 are PieFed gaps (unsupported), 60 are features the app lacks (each from the app's
source or screens), 17 cannot be driven in the harness (each with its reason), 12 are blocked by a
step they need, 1 fails as a known problem (AntennaPod's played sync), and 54 have no driver yet. The
untested steps are mostly Voyager Android's and the Lemmy apps' composing (images, languages, profile edits),
Pixelfed's and PixelDroid's albums, hashtags and messages, P2Play's channel steps, Fedilab's media and the Mastodon
apps' lists. The whole web log is kept with each run, and no call was answered with a server error.
