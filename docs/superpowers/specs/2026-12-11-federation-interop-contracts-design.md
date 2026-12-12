# Federation interop contracts

Status: for Lemmy, the documents we serve (§4 to §4.4), the activities we send (§5) and what we receive (§6) implemented 2026-12-11; what we receive from Mbin, Mastodon and PeerTube (§6.1, §6.2) and what Mbin, Mastodon and PeerTube read of ours (§3.5 to §3.7) the same day; later phases proposed.

## Problem

Our documents were tested against our own specs, never against what the servers reading them require. Secure mode's
minimal actor document left out `outbox`, which Lemmy needs to read a Person or a Group, so every Lemmy server refused
everything we sent for about ten days. Nothing in the suite knew Lemmy's rules, or any other implementation's.

## Goal

A test fails when a document we serve or send is one a peer cannot read: a required field missing, a value of a
shape it rejects, a type name it does not take. The rules come from each peer's own source at a pinned release,
read mechanically where the source is declarative, and each rule names the source line it came from, so it can be
refreshed when the peer releases.

Both directions, in phases:

1. What we serve and send parses on their side (this spec's §4 and §5).
2. What they send parses on ours, from documents captured from each implementation (§6).

Implementations, in rough order of our traffic: Lemmy, Mbin, PieFed (other versions), Mastodon, PeerTube, Castopod,
Misskey and Sharkey, GoToSocial, Pleroma and Akkoma, Friendica, Pixelfed, and the rest.

## §3 Contracts

### §3.1 Rust servers (Lemmy): `interop/rust_models.py`

Lemmy reads every document into serde types (`crates/apub/src/protocol/`), through the `activitypub_federation`
library and the `activitystreams-kinds` crate. serde's derive is declarative, so the types are read from the source:

    python3 -m interop.rust_models lemmy lemmy=0.19.22=<lemmy>/crates/apub/src \
        activitypub_federation=0.5.12=<crate>/src activitystreams-kinds=0.3.0=<crate>/src \
        > tests/fixtures/ap_contracts/lemmy.json

The library versions are the ones in Lemmy's `Cargo.lock` at that tag; the crates are fetched from crates.io and
checked against the lock file's checksums. Kept, per type: a struct's fields under their JSON names (`rename_all`,
`rename`, `alias`), which are required (not an `Option` without `deserialize_with`, no `default`, not `flatten`),
and the helper named in `deserialize_with` (`one_or_many`, `one`, `skip_error`, `not_present`); a newtype as its
inner type; an enum's variants (unit ones as their strings, `untagged` ones as the types they hold); generic
parameters; and `objects`, each `impl Object`'s `type Kind` (the document Lemmy fetches for an `ObjectId<ApubPerson>`).
Every type names its source file and line. Anything the reader cannot express exactly (a manual `impl Deserialize`,
an unknown `deserialize_with` helper, an externally tagged enum with data, a type defined twice) stops the read
rather than guess. `#[cfg(test)]` modules are skipped.

### §3.2 The checker: `tests/ap_peer_contract.py`

`check(document, type, contract)` applies serde_json's rules and answers two lists, each entry a path and what is
wrong there:
- **refusals**: what fails the peer's parse, so it drops the whole document, and every activity that needed it;
- **losses**: a field read with `deserialize_skip_error` whose bad value the peer silently drops (an avatar it cannot
  read), keeping the rest.

A URL is what Rust's url crate parses (a scheme; a host for http and https). A date is RFC 3339 with an offset, as
chrono requires. Unknown fields are ignored, as serde does by default. A type the contract does not define raises
`Incomplete`: a contract with a hole never passes a document.

### §3.3 Proof against the peer's own verdicts

Lemmy's sample documents (`crates/apub/assets/lemmy/`, 41 files, Lemmy's own test hosts) are vendored unchanged in
`tests/fixtures/ap_documents/lemmy-0.19.22/` with the type each is parsed as in Lemmy's own tests
(`test_json::<T>`, `test_parse_lemmy_item::<T>`). The checker must accept every one Lemmy's tests parse and refuse
the one they require to fail (`objects/note.json` as a `Page`). During development it also agreed with all 121 of
Lemmy's test cases, the 80 from other implementations included; those documents name real people and servers, so
they are not vendored.

### §3.4 Later contracts

- **Mbin** (PHP, Symfony): done (§3.5).
- **Mastodon** (Ruby): done (§3.6).
- **PeerTube** (TypeScript): done (§3.7).
- **Castopod**, **Misskey**, **GoToSocial**, **Pleroma**: as their traffic warrants.

Hand-read rules use the same contract file shape, so one checker serves all.

### §3.5 Mbin, read by hand (done)

`interop/mbin_rules.py` holds what Mbin 1.11.2's inbox requires of a document, read from its handlers (each type and
field names the line under Mbin's `src/`), and writes `tests/fixtures/ap_contracts/mbin.json` in the shape §3.1
describes; a test keeps the file equal to its output. A rule is what production Mbin does: Symfony's
`php_errors.throw` is off there, so a missing key reads as null, and a rule is required where that null, or another
shape, reaches a typed parameter (every file is `strict_types`), a check that throws, or a return that drops the
activity. `ObjectId<User>` marks an actor Mbin passes to a `User` parameter or ignores otherwise: an Accept, a Like,
a Follow, an Update from a Group are not acted on.

`tests/mbin_inbox.py` routes a delivery as Mbin's `ActivityHandler` does (an Announce of an activity unwrapped and
its activity dispatched by type; an Undo by what it undoes; an Accept or Reject only of an embedded Follow) and adds
the rules that relate fields: every id's origin is its actor's, the embedded objects' included
(`verifyActivityActorOrigin`); a Note or Page is public or addressed to the author's followers; a Note has a body or
an image, and its later images and its videos carry a `mediaType`; an Add's or Remove's target is the stored Group's
`attributedTo` (Mbin reads the moderators there, never `moderators`) or `featured`; a ban's `expires` is ahead; a
Flag names something by string; Mbin deletes no private message.

Proof against Mbin's own verdicts (`tests/test_mbin_inbox.py`): all 111 of its snapshots of what it sends pass, save
the ten its own inbox has no use for (an Undo of an Announce, which it routes and ignores; a magazine's Accept, which
it ignores, and Reject, which fails on a Group actor). Then each rule refuses a sample. Every cited line was
checked against the source (the Follow handler's citations were corrected), and the proof caught one rule read too
strictly (an entry's `source` may be a string).

Checked against it:
- what we serve (`tests/test_ap_contract_mbin_served.py`, `tests/test_ap_contract_mbin_domains.py`): a person, a
  community, the instance actor, the community's moderators, featured and followers collections, a post and a
  comment, and the WebFinger answer Mbin asks on the actor's own host, signed (Mbin signs every fetch), secure mode
  off and on, and on a sister domain in the golden world (avatars, banners, profile fields). All readable.
- what we send (`tests/test_ap_contract_mbin_sent.py`): §5's scenarios, driven against an Mbin server; each sends
  Mbin what it sends Lemmy, and each delivery is checked. All taken, save what Mbin has no use for, pinned: an Undo
  of a Delete (Mbin routes none, so a restored post or comment stays deleted there), a Delete of a private message
  (no branch for one), our community's Accept (ignored; Mbin subscribed its member at the Follow) and Reject (fails
  on a Group actor), and the Undo of a member's boost (the boost is Mbin's upvote, and stays).

No defect of ours was found.

### §3.6 Mastodon, read by hand (done)

`interop/mastodon_rules.py` holds what Mastodon 5.0.1 requires of a delivery (read at 4.5.19, brought to 5.0.1 by
§7) and of an actor it stores, read from
`app/lib/activitypub/activity/*.rb`, its parsers and services (each type and field names its line), and writes
`tests/fixtures/ap_contracts/mastodon.json`. `tests/mastodon_inbox.py` routes a delivery as Mastodon does: the AS
context and the signer as actor; dispatch by type (no Dislike, EmojiReact or Lock); a Create's object of the signer's
host, its visibility per key from the object or else the activity, kept only when it relates to a local account (a
follow, a reply, a mention, a personal delivery); an Update of an account by itself only, a status's text edit only
with `updated`; a Delete only of the signer's own status; an Undo by what it undoes; a Flag filed only against the
accounts it names; an Announce from a followed actor or of a local status, the object fetched when unknown, and only
a status, a Create or an Announce of its own host taken there. `mastodon_reads` checks an actor (id the URL fetched,
the username pattern, an inbox, an Image icon) and `webfinger_loops_back` the WebFinger answer at
preferredUsername@the id's host.

Proof (`tests/test_mastodon_inbox.py`): every delivery Mastodon made in the harness passes, read as the server it was
sent to; each rule refuses a sample.

### §3.7 PeerTube, read by hand (done)

`interop/peertube_rules.py` holds PeerTube 9.0.0's validators (read at 8.3.1, brought to 9.0.0 by §7) (`server/core/helpers/custom-validators/activitypub/`)
and writes `tests/fixtures/ap_contracts/peertube.json`. `tests/peertube_inbox.py` adds its URL rule (http or https, a
host with a top-level domain: `as:Public` is no URL in `to` or `cc`), the signer as actor, a comment's public or
unlisted audience and the walk of its thread to a video (each fetched step of its own host, by an account), no Update
of a comment, an Accept or Reject only at the follower's own inbox, a Like or Dislike only of a local video, an
Announce only from a channel or an instance and only of a video, a Flag's reason of 2 to 3000 characters in
`content`, and an actor's name, key and owner, a channel's owning Person of its own host, and the icon types it
keeps.

Proof (`tests/test_peertube_inbox.py`): every delivery PeerTube made in the harness passes, and the actors it served
are created; each rule refuses a sample.

Checked against both:
- what we serve (`tests/test_ap_contract_mastodon_served.py`): a person, the instance actor, a community and a video
  channel, their WebFinger answers (Mastodon's loop-back included), follower counts, a post and a comment Mastodon
  fetches, signed, secure mode off and on. All readable, save that PeerTube cannot create our ordinary community
  (pinned below).
- what we send (`tests/test_ap_contract_mastodon_sent.py`, `tests/test_ap_contract_peertube_sent.py`): §5's
  scenarios that apply, each delivery checked with the signer the key id names (the `sent` fixture now records it),
  and each signer readable.

Defects found and fixed:
- A report carried its reason only in `summary`: PeerTube refuses a Flag without `content`, and Mastodon takes
  `content` as the report's comment. Every Flag now carries the reason in both. Mastodon files a report only against
  the accounts a Flag names, so the copy to a Mastodon server names the author first, then the post or comment.
- A comment in our community reached Mastodon as the community's Announce of its Create, whose id Mastodon fetches:
  the Create is not served on its own, so the comment never arrived. Mastodon (and every microblog server) now gets
  the comment's id announced, as a post's, and an edit as the author's own Update.
- A post or comment removed in our community reached Mastodon as the community's Announce of the Delete, which
  Mastodon drops (it deletes a status only at its author's word). It now gets the author's own Delete, signed by the
  author when the author is ours (a moderator's removal too, its reason kept here, as R-FODELETE already does); a
  remote author's removal is theirs to send. A community's own deletion keeps the Announce.

Pinned, what the peer has no use for:
- Mastodon: no Dislike; no Undo of a Delete, and a deleted status's id is tombstoned, so a restored post, comment or
  message stays deleted; our community's Announce of a vote, a moderation action or an Undo (it fetches the inner
  activity and takes only a Create or an Announce); a Page is shown as its title and link, not its body.
- PeerTube: it creates a Group only as a channel of one of its host's Persons, and our ordinary community names its
  moderators collection, so no PeerTube account can follow it (video channels name their owner and are followed); no
  comment edits; no Undo of a Delete; no private messages; votes on comments; a person's boost (only channels and
  instances share).

## §4 Documents we serve (phase 1: done for Lemmy)

`tests/test_ap_contract_lemmy_served.py` fetches each document through the test client from a realistic world (local
users with their profile ids, a keyed community with a moderator, a post, a comment, a private message to a Lemmy
user) and checks it against the type Lemmy reads it as:

| Path | Lemmy type |
|---|---|
| `/u/<name>` | `Person` |
| `/c/<name>` | `Group` |
| `/actor`, `/` | `Instance` |
| `/post/<id>` | `Page` |
| `/comment/<id>` | `Note` |
| `/private_message/<id>` | `ChatMessage` (served only to a signed fetch from the recipient's server) |
| `/c/<name>/outbox`, `/followers`, `/moderators`, `/featured` | `GroupOutbox`, `GroupFollowers`, `GroupModerators`, `GroupFeatured` |

each in four forms: secure mode off and on, each to an unsigned fetch and to a signed one. Under secure mode an
unsigned fetch gets the minimal actor document, which must parse too, or a 401 (Lemmy retries signed). Both lists
must be empty: no refusal and no loss.

A guard test lists every GET route of the ActivityPub blueprint: each is in the table above, or in `NOT_HERE` with
the reason Lemmy never parses it, or the later section that will (feeds §4.3, WebFinger and NodeInfo §4.4, announced
activity ids §5). A new route fails the guard until it is placed.

Found and fixed in phase 1: `/actor` had no `published`, which Lemmy's `Instance` requires, so Lemmy could not read
our instance actor. Both instance actor documents now carry the site's creation date, and leave a date out rather
than answer 500 when a never-saved `Site()` has none.

### §4.2–§4.4 Every domain, feeds, WebFinger and NodeInfo (done)

`tests/test_ap_contract_lemmy_domains.py` uses the C3 golden world (accounts and communities with avatars, banners and
profile fields, a feed) on the primary domain and on a federating sister (shop.example), with a post and a comment on
the sister, and checks the actors, collections, instance actors and WebFinger answers on both. The contract gained the
types Lemmy reads outside its ActivityPub crate, named as `roots=`: the library's `Webfinger`, and lemmy_routes'
`NodeInfoWellKnown` and `NodeInfo`, which its scheduled task reads a peer's software with.

- **NodeInfo** is checked the way Lemmy reads it: `/.well-known/nodeinfo`, then the first link whose rel starts with
  `http://nodeinfo.diaspora.software/ns/schema/2.` (ours: 2.0), read as `NodeInfo`. It parses. Found and kept: 2.1's
  `metadata.capabilities` (upstream's list of the FEPs implemented) is an array, and Lemmy reads `metadata` as text to
  text, so it could not read 2.1 at all. It never follows 2.1 while 2.0 is listed first, as upstream ordered it "to be
  more similar to Lemmy"; a test pins both facts, so a change to the order or the field shows.
- **Feeds** (`type: Feed`) are PieFed's own: Lemmy's search reads an unknown address as `PersonOrGroup` and refuses a
  feed on its type alone, which is right. A test pins that the type is the only refusal.

## §5 Activities we send (done for Lemmy)

`tests/test_ap_contract_lemmy_sent.py` drives the code that sends each activity, against a remote Lemmy community where
a Lemmy user posts and a local community a Lemmy server follows, and captures every delivery where both transports sign
it (`HttpSignature.signed_request`: the Celery `post_request`, and the `piefed_notifs` fan-out), serialized at that
moment. Each scenario asserts the exact sequence it delivers, so one that stops sending fails.

Lemmy's shared inbox reads a delivery as `SharedInboxActivities`, whose last variant (`RawAnnouncableActivities`, only
`{id, actor}`) takes almost anything; Lemmy then rebuilds a raw activity and parses it as `AnnouncableActivities`, and
an `Announce` holds its activity in the same raw form. `lemmy_inbox()` follows both stages, so a delivery passes only
if Lemmy can act on it.

Covered: votes on posts and comments and their undoing; posts and comments created, edited, deleted and restored, in a
Lemmy community and Announced from ours; votes Announced from ours and sent to the author; a report; joining and
leaving a community; following and unfollowing a person; a private message, deleted and restored; and in our
community a lock and unlock, a pin and unpin, a moderator added and removed, a ban and unban, and a community update.

Found and fixed: an `Add` or `Remove` to a local community's `featured` collection (pinning a post) carried
`"target": null`, as no creation path stores `ap_featured_url` (and the API's stores no `ap_moderators_url`, so a
moderator change in an API-made community did too). Every peer refuses that, PieFed's own inbox included ("Add has no
target"). The target is now the collection id the Group document publishes (`community_target`,
app/federation_urls.py); for a remote community, the URL its document named.

Found and kept: Lemmy 0.19 takes no `Update` of a `Person` in any inbox (it refetches profiles), so a profile update
sent to a Lemmy server is refused on its type alone, harmlessly; a test pins it.

Also covered: what a moderator of a Lemmy community sends it (a lock, a pin, a removal and its restoring, a ban, each
undone), and the `Accept` our inbox answers a Lemmy user's Follow with, driven through `process_inbox_request`.

References are checked as Lemmy fetches them: `check(..., resolve=)` takes a resolver naming the type of document a URL
serves, and a reference Lemmy dereferences (`actor`, `object`, `inReplyTo`, `attributedTo`; addressing is only
parsed) must lead to the document its `ObjectId<...>` expects, or a variant of that union. Without it a person's
`Announce` passed, as its actor is a URL like any other.

Found and kept, each pinned by a test: Lemmy takes no `Reject` (our answer to a banned user's Follow) and no
`Announce` from a person (a member's boost, sent to the author's server), so both are refused there, harmlessly.
Poll votes and answers are PieFed's own: Lemmy has neither polls nor answers, and is never sent them.

### §5.1 What we relay (done)

A member on another server who posts, comments, votes, deletes or moderates in one of our communities sends it to the
community, which Announces it to every server that follows it (`announce_activity_to_followers`), the member's own
server excepted. `tests/test_ap_contract_relayed.py` drives it with real peers' activities and checks every relayed
delivery by the follower's rules:
- Lemmy 0.19.22's own samples, as a Lemmy member sends them to our community, relayed to a Lemmy, an Mbin and a
  Mastodon follower;
- Mastodon's recorded reply (4.5.19 when written; 5.0.1 since §7), edit, like and delete in our microblogs community, relayed to a Lemmy and an Mbin
  follower;
- Mbin 1.11.2's snapshots of what a member or a moderator sends a magazine's server, our community being the
  magazine, relayed to a Lemmy and another Mbin follower.

All taken, save, pinned: Mastodon fetches the activity an Announce names and takes only a Create there, so a relayed
edit, vote or deletion is of no use to it (a member's reaches it from the member's own server); Mbin routes no Undo of
a Delete; and Mbin names a link post's URL as `source`, which Lemmy drops while keeping the post.

Found and fixed: a moderator on another server who locked or unlocked a post or comment, pinned or unpinned a post,
added or removed a moderator, or banned or unbanned someone in one of our communities had it applied here and relayed
to nobody, while a local moderator's is announced (shared/tasks: locks, adds, bans), so followers never saw it. Each
is now relayed when it succeeds (`relay_moderation`), an Undo as the Undo.

Next: keeping the contracts current (§7).

## §6 What peers send us (done for Lemmy's samples)

`tests/test_ap_contract_lemmy_received.py` delivers each of Lemmy 0.19.22's own sample activities (the 29 under
`activities/` its tests parse) to our inbox, in an order where each one's subject exists. An activity in a community
arrives Announced by it, as a follower receives it; a Follow of one of our communities, an Accept of our Follow, a
private message, a report and an account deletion arrive as they are. The documents are read as sent, except that
every URL is https, the hosts move under `.example` (Lemmy's own test host is one of them), and a document addressed
to a party on our side names that party. The two Lemmy servers answer our fetches as Lemmy would: an object as its
latest activity carried it, 410 once deleted. Each document must log the outcome the test gives and have its effect
(a post stored, a vote cast or taken back, a moderator added, a post pinned or locked, a ban, a PM deleted and
restored, an account deleted). Lemmy's Person and Group documents, fetched, are stored with their keys and
collections.

Found and fixed:
- A Like or Dislike from someone whose vote already points that way went through the UI's toggle (`Post.vote`) and
  took the vote away: a vote reaching us twice (directly and Announced, or retried after the dedupe window) was
  lost, and Lemmy's sample of an author's Like of their own comment removed the vote they cast by writing it. Only an
  Undo takes a vote back now; a repeated vote logs `Vote already cast` (ignored). An EmojiReact with a new emoji
  still changes the emoji.
- An Accept that matches no follow request we hold (answered twice, or of a Follow we never sent) was dropped with no
  row in the incoming-activity log; it logs `Accept of a Follow this server holds no request for` (ignored).

- A moderator on another server edits a Lemmy community, which Announces the Update: its id is on the moderator's
  server and its object, the Group, on the community's, so the check on Announced content (`verify_announced_inner`,
  security phase S4) refused it, and the edit reached us only when the Group was next refetched, a day after it last
  was. The Owner's decision (2026-12-11): an Announced Update whose object is the announcing Group itself is taken,
  with the object replaced by the copy the Group's own server serves (`_announced_group_update`), so nothing the
  moderator's server says about the Group is trusted. An Update of any other Group, or a Create of the Group, is
  still refused.

### §6.1 Mbin (done for its snapshots)

`tests/test_ap_contract_mbin_received.py` replays Mbin 1.11.2's 111 snapshots of the activities it sends (its own
tests' `JsonSnapshots`, vendored unchanged in `tests/fixtures/ap_documents/mbin-1.11.2/`), each in a world of its
own where its subject exists, the way it reaches us: a magazine's Announce and a user's boost as a follower gets
them; what an Mbin user sends a magazine's server as our community gets it, the magazine being ours (Mbin's
`/pinned` named as the `featured` our Group publishes, as Mbin does for a remote magazine); a private message, a
Follow and the answer to one with the party on our side named. Mbin's snapshot driver scrubs ids, string objects,
`inReplyTo`, dates and keys; the test fills them back by Mbin's URL patterns from the test's name. Each must log the
outcome the test gives and have its effect.

Found and fixed:
- A report with no reason crashed the inbox task: Mbin sends `"summary": null, "content": null`, and the reason was
  sliced (`None[:255]`). Only text is a reason now, summary first, then content; a list was stored as `{not,text}`.
- An Add or Remove of a moderator in a community made through the API was 'Unknown target': the API stores no
  `ap_moderators_url`, and the target was compared with that column alone. A local community's target may also be
  the collection id its Group publishes (`collection_ids`, app/activitypub/routes.py).
- An Announced Delete of something not held here (Mbin relays an account's Delete of itself) returned with no row in
  the incoming-activity log; it logs `Delete: cannot find` as the direct one does.

Found and kept, each pinned: PieFed lets only a moderator lock a post (Mbin lets the author); an Announced profile
Update and a moderator's Update of a remote magazine sent past the magazine are refused (a document comes only from
its actor, interop C1 item 2); a boost of a comment is fetched and left (PieFed records boosts of posts).

### §6.2 Mastodon and PeerTube (done for what the harness drives)

`interop/capture_peer_activities.py` drives a real Mastodon 5.0.1 (`bob`) and PeerTube 9.0.0 (`carol`; 4.5.19 and 8.3.1 until §7) in the
interop harness through each thing they do to a PieFed member, a community or a post, and records what PieFed's
inbox got for each step, in order (`tests/fixtures/ap_documents/<peer>-<version>.recorded.json`). Mastodon: follow
and unfollow alice and a community, reply and edit and delete the reply, like and boost and take both back, mention,
write directly, post a status and a poll, edit the profile, remove a follower, report, block and unblock. PeerTube:
subscribe and unsubscribe, like and dislike and take it back, comment and delete it, and, alice following a channel,
upload, rename, comment on, and delete a video, and edit the channel and the account.

`tests/test_ap_contract_mastodon_received.py` and `tests/test_ap_contract_peertube_received.py` replay each recording
(`tests/ap_recorded_replay.py`) in one world holding what the harness held, the harness's PieFed named as the test
server, the peer served from the recording; each step must log the outcomes the test gives and have its effect.

Found and fixed (each in the harness first, then pinned by its own test):
- Mastodon's report crashed the inbox task: its Flag names the reported account and statuses as a list, and the list
  was looked up as one post id. The first post or comment named is reported now, else the account.
- Mastodon's unblock crashed the task: an Undo of a Block was read as a lifted community ban and its `target` read
  unchecked. An Undo of a Block with no target lifts the person's block, as a Block with none makes it.
- A Mastodon status that mentions someone on another server became a link post to their profile: the first link in
  the body off the author's host was taken as the post's link. A mention or a hashtag is not (the post's `tag` list,
  or a link whose text starts with @ or #).
- A boost of a post held here was recorded with no row in the incoming-activity log; it logs a success.
- PeerTube changes a rating by sending the new one before the Undo of the old: the Undo of the Like took the dislike
  just cast away. From a PeerTube server an Undo of a Like takes back only a like, of a Dislike only a dislike. Not
  from others: Lemmy names every vote it undoes a Like (its `undo_dislike_page.json`), and a first version of this
  fix, applied to every server, kept the dislikes Lemmy users took back; the Lemmy replay (§6) caught it.

Seen and kept: PeerTube's instance actor's activities are dropped at the shared inbox (upstream, logged as 'PeerTube
View or CacheFile activity', which is loose for its Announce of a new video); a remote account under a day old may
send three posts and no private message (the harness's `bob` was that new).

Mastodon's and PeerTube's inbox rules by hand: done (§3.6, §3.7).

Checked live (§8, `interop/test_contract_fixes.py`): against Mastodon 4.5.19 and PeerTube 8.3.1 in the harness (and
again on 5.0.1 and 9.0.0, §7), a
comment in our community reaches Mastodon through the community, its edit, its author's delete and a moderator's
removal follow, and our reports file a Mastodon report against the author and a PeerTube abuse report, each with the
reason. The same full run found `interop/test_loops.py`'s upload never reaching alice's Loops follower: since the
microblog feed setting (2026-11-22) a member's community posts go to the member's followers only when the setting
carries them, and the test predated it; it now sets alice's for its module, and waits for her own follower.

Next: what we relay from other servers (§5).

## §7 Keeping contracts current

The contract records the versions it was read from. A peer release is picked up by rerunning the reader at the new
tag and reviewing the contract diff: a newly required field is a defect in what we serve, found before peers on
that release refuse us.

`interop/contract_versions.py` says which contracts are behind: it compares the release each was read from with
the newest stable release tagged in the peer's repository (`git ls-remote`, no clone) and exits 1 when one is behind.
Whether it runs on a schedule, and how often, is the owner's to set.

Its first run (2026-12-11): Lemmy 0.19.22 and Mbin 1.11.2 current; Mastodon behind (4.5.19, newest 5.0.1) and
PeerTube behind (8.3.1, newest 9.0.0). Both were brought current. A hand-read contract is brought to a new release by
reading the diff of the files its rules cite (and the signature and fetch code around them) and changing each rule
that moved; every citation of an unchanged line is mapped to its new line from the diff's hunks, a line in changed
code re-read by hand.

What changed for what we send, Mastodon 5.0.1:
- an HTTP signature verifies only by a key whose `id` is exactly the keyId and whose `owner` is the actor's id
  (signature_verification.rb:102-107; fetch_remote_key_service.rb:47-56; PAS:380-411): `key_verifies`, checked for
  every delivery we send (test_mastodon_verifies_each_signature). Every one passes. (A local community whose stored
  public URL differs in case from its actor id would sign with a key id it does not publish; both creation paths
  lowercase names, so only a row older than that rule could.)
- a fetch of a known id follows no redirect (JLD:194-204, 236); our fetches already had to answer 200 at the URL;
- `preferredUsername` may be replaced by a `webfinger` (FEP-2c59); the WebFinger loop-back runs only for an account
  new to Mastodon or whose handle changed (PAS:134-178);
- an attachment with an `href` is a link made a preview card, not passed over (act/create.rb:306-310): our link
  posts' Link attachments now give a card;
- FeatureRequest is dispatched; a FeaturedCollection tag and Update are read: none of them is anything we send.

PeerTube 9.0.0:
- a Like, Dislike, Follow, and an undone Like or Dislike, need an id of the actor's host; ours are;
- an Accept or Reject must answer the Follow PeerTube sent, by its id or by an embedded Follow of that follower and
  the signer (lib/activitypub/follow.ts:55-79); ours embed the Follow;
- an Undo may name what it undoes by URL; an Undo of a Follow may embed its object;
- a Create may name its object by URL, fetched and checked as if embedded;
- a Flag's reason is the first usable of `content` and `summary`, else a default; its object may be a list (the first
  20) and may name a channel (reported against its account); 50 reports a host an hour;
- an actor's outbox, followers and following must be of its host, and neither its id nor an inbox of PeerTube's own;
  of `icon` and `image` the first 10, dimensions 0 to 10000, one per width are kept;
- a channel's owner is sought among the first five `attributedTo` of the channel's host, each fetched (an embedded
  one is not trusted);
- a collection count that is no count is counted 0, no longer failing the actor's creation;
- every document PeerTube fetches must be served as application/activity+json, or application/ld+json with the
  ActivityStreams profile; asked with PeerTube's Accept header, every actor, post and comment of ours is
  (test_peertube_takes_what_we_serve_as_an_activitypub_type);
- comments are cut to 100000 characters.

Nothing we send or serve is refused by either release.

`.github/workflows/contract-versions.yml` runs the checker monthly (the owner's choice, 2026-12-11) and on demand;
a run fails when a contract is behind. GitHub starts scheduled runs only from the default branch's copy of the file.

The harness (§8) was moved to Mastodon 5.0.1 and PeerTube 9.0.0 (images pinned by digest). Every live test passed
(43). `interop/capture_peer_activities.py` now writes whole recordings (`--split`): the peer's version from its
NodeInfo, the actors it served, fetched signed as our instance actor, and the steps. The recordings were captured
again on the new releases and replace the old ones; PieFed's outcome for every step is the same as before. The tests
take bob's and carol's ids from the recording instead of naming them.

Found by the new recording: Mastodon 5 serves an actor document only to a signed fetch unless its admin turns that
off (`authorized_fetch` unset now means `actors`: app/helpers/authorized_fetch_helper.rb:4-21). Our first fetch of an
actor already asked again signed on a 401, but the scheduled refresh of a user, community or feed signed only when
the plain fetch raised, and a 401 does not raise, so such a profile was never refreshed. It now asks again signed on a
401 (`_signed_after_401`, tests/test_ap_refresh_signed_fetch.py).

## §8 Live runs

Optional, before releases rather than on every push: real Lemmy, Mastodon and PeerTube containers in the interop
harness fetching and parsing our documents end to end, which also exercises the checks after the parse (id and
domain matching, signatures) that a static contract does not.
