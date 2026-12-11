# Custom emoji from Mastodon and other microblog servers

Status: implemented 2026-12-10.

## Problem

Custom emoji (`:blobcat:`) reach us in two ways, and we used only one:

1. **The Lemmy site document.** The daily instance refresh (`refresh_instance_profiles`) reads `custom_emojis` from a
   Lemmy or PieFed peer's `/api/v3/site` and stores them in `Emoji` under that peer's `instance_id`.
2. **`Emoji` tags on ActivityPub objects.** Mastodon, Misskey, Akkoma, Pleroma, GoToSocial and PieFed itself put an
   entry `{"type": "Emoji", "name": ":blobcat:", "icon": {"type": "Image", "url": "…"}}` in the `tag` of every
   Note, Page, ChatMessage, EmojiReact and actor (Person, Service, Group) whose text uses one. We ignored them.

So a Mastodon user's emoji never reached the `Emoji` table, and their posts, comments, DMs, bios, display names and
reactions showed the raw `:blobcat:` text.

Rendering had a second fault: `allowlist_html` replaced every `:token:` it knew from **any** instance
(`get_emoji_replacements`, one global table keyed by token). A remote post containing `:blob:` was drawn with whichever
server's `:blob:` the table returned, not the author's. The `<img>` it inserted also had no alt text (a screen reader
read nothing), a fixed 30×30 size, and the URL inserted without escaping.

Finally the Mastodon client API returned `emojis: []` on every status and account, so apps (Tusky, Ivory, Elk) could
not draw them either.

## Design

### Learning (`app/activitypub/custom_emoji.py`)

- `emoji_tags(obj)` reads an object's `tag` (a list or a single object) and returns `{lower token: (token, url)}` for
  entries whose `type` is `Emoji`; `name` must be a shortcode (`:x:`, or `x`, colons added) of 1–48 characters of
  `[A-Za-z0-9_+-]` (fits `Emoji.token`, String(50)); `icon` (object, list or string) must yield an `https` URL of at
  most 1024 characters with no whitespace, quote or angle bracket. At most `EMOJI_TAGS_MAX` (64) entries are read.
- `learn_emoji(obj, instance_id)` stores those under `instance_id` (insert, or update the URL when it changed). It
  learns nothing for a hosted domain's instance (ours are the admin's list, on row 1), for a missing instance, a banned or not-allowlisted
  one, or a URL `emoji_filter` excludes. It returns the map the content should render with (below).
- `instance_emoji(instance_id)` is one instance's `{lower token: url}`, memoized (300 s) and cleared with
  `get_emoji_replacements` by `forget_emoji()` whenever a row or the filter changes (here, the admin emoji pages,
  the daily refresh). An existing row is matched in any case (`:BlobCat:` and `:blobcat:` are one emoji).
- `remote_emoji(obj, instance_id)`: the map remote content renders with: the instance's known emoji, overridden by the
  object's own tags. Never another instance's emoji, never ours: a remote author who writes `:smile:` without such an
  emoji gets the text.

### Rendering

`allowlist_html(..., emoji=None)`: `None` keeps the old behaviour (local content: every known emoji, for local
authors who use a remote one); a dict substitutes only its own tokens. Every remote ingestion path passes
`remote_emoji(object, author's instance_id)`: new and edited posts, comments, private messages and chat messages, and a
remote user's bio (`about_html`) when their actor is created or refreshed. The `<img>` becomes

```html
<img class="custom-emoji" alt=":blobcat:" title=":blobcat:" src="…" loading="lazy" referrerpolicy="no-referrer">
```

with the URL and token HTML-escaped, sized `1.5em` high by CSS (both UIs). Tokens inside a tag (an attribute) are
not replaced. `allowlist_html` keeps `referrerpolicy` on an `img` only when it is `no-referrer`.

Content stored before this change keeps its stored HTML; it is re-rendered when the post is next edited or
re-fetched.

### Display names

A remote user's display name (`User.title`) stays plain text. The Jinja filter `name_emoji(user)` escapes it and
replaces only the user's own instance's emoji (`instance_emoji`), learned from the actor's tags. It is used where a
name is shown as a heading or author line: `render_username` (classic UI and its themes) and the profile page heading
(both UIs). A local user's name is escaped as before.

### Reactions

An incoming `EmojiReact` (or a Misskey `Like` with `content`) whose content is a custom emoji: its tags are learned
under the reacting user's instance before the vote is recorded, but only when the reactor's server sent it; one
relayed in an `Announce` teaches nothing, since the relay could put its own image under the reactor's instance.
Instead, when the reactor's instance has no image for that emoji yet, the reaction is fetched by its id from the
reactor's own server (only an https id on the host and port of their actor id) and learned from that copy, provided it is the same
reaction: the same id, a `Like` or `EmojiReact` by the reactor, with that emoji as its content. A community relays
its members' votes this way, so without the fetch a remote member's custom reaction in a community on another server
was only ever drawn as text. A known emoji is never fetched again, and a failed fetch leaves the reaction as text.
A failed fetch (no answer, or not that reaction) also backs off that relay and the reactor's instance as a pair, on
the schedule of outbound delivery retries: nothing that relay passes on from that instance is fetched for 1 minute, then 2, 4 and so on, at most 15360 s (about
4 hours); a fetch that matches clears it (Redis `emoji-relay-fetch:<relay host>:<instance id>`; the relay is the
Announce's actor, and an Announce naming none gets no fetch). Per pair, so a relay sending made-up ids backs off only
itself: the same reactor's reactions relayed by another community's server are still fetched. What a fetch confirms is
committed at once, since the vote it came with may already be recorded.
`update_reaction_cache` (posts and comments) draws a
custom reaction with the reactor's instance's image first, then ours, instead of whichever row the token matched.
Reactors whose servers draw the same shortcode differently are shown as separate reactions.

### Language variants

The other languages of a `contentMap` are drawn with the object's own tags only (no learning there; the main
content learned them), less any URL the admin's emoji filter excludes.

### Mastodon client API

Statuses and accounts get `emojis`: Mastodon's `CustomEmoji` (`shortcode`, `url`, `static_url`,
`visible_in_picker`, `category`) for each token used in the status's content (or the account's display name and bio)
that the author's instance (remote) or our table (local) has. In the status `content` and account `note`, each
`img.custom-emoji` goes back to its `:shortcode:` text, which is what clients expect to substitute.

### Outgoing

The token pattern for Emoji tags on our own posts and comments accepts 1–48 characters (was 20), matching what we
can now store; a token is matched in any case and sent once, ours first (several instances may now have it).
`get_emoji_replacements` likewise prefers ours for a shared token.

## Limits and abuse

The tags are the sender's word about their own content, as for Mastodon. At most `EMOJI_PER_INSTANCE_MAX` (2000) emoji are
learned from one instance; past that its known ones still update and draw, and new ones are left as text. A URL is only ever shown as an `<img>`
hot-link (`referrerpolicy="no-referrer"`), as before; we never fetch it. The only fetch is of a relayed reaction
from its origin, as above: once per emoji an instance does not have, capped like any object fetch. The per-object cap, the instance ban list and
allowlist, and `emoji_filter` bound what a peer can store.

## Known limits

- Learned emoji are ordinary `Emoji` rows, so they appear in the reaction picker (after ours and trusted instances')
  and on the admin Emoji page, as the Lemmy site documents' always have. Only emoji someone actually used reach us,
  so the growth follows use; a picker that offers only ours and trusted instances' would be a separate change.
- A remote display name is drawn with its instance's emoji as last learned; there is no per-user record of which
  emoji a name used.
