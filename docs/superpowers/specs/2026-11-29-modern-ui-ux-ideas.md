# Modern UI: ideas for making it personal, and a visual direction

Status: PROPOSAL for the owner to choose from (MU21), 2026-11-29. Not a spec. Ideas the owner accepts move into
`2026-11-29-modern-ui-design.md` as rulings.

Goal (owner): compete with the social media incumbents, and make community discussion and microblog conversation feel
more personal.

**Evidence.** This is a desk-research summary. The research base is thin and mostly correlational. Product claims
come from vendor posts and press. The sources (§6) were gathered by a research pass and have not all been re-checked;
check a source before quoting it.

## 1. The finding most ideas rest on

In a study of 2,826 Reddit users across 281 subreddits, reciprocal reply chains and prosocial language predicted
members' *sense of virtual community*. How people wrote explained more of it (about 30%) than how the conversation was
structured (Weld et al., 2025). On YouTube, comments the creator "hearted" within an hour drew 22-27% more replies
over the next day (Choi et al., 2024). On Reddit, positive feedback made newcomers contribute more, and learn the
community's norms sooner (2024).

So "personal" means mostly this: **seeing that particular people answered you and recognised you.** It does not
mean more customization. The UI should make reciprocity visible and answering cheap, and should keep vanity metrics
quiet.

## 2. Ideas

Cost is for this server-rendered stack: S = days, M = a week or two, L = more. "Fed." says whether it works across
ActivityPub.

### A. Presence and identity

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 1 | **Relationship line on profiles:** next to Follow, "Follows you", "You've replied to each other 14 times", "Both in c/woodworking", and a private note about them. | Mastodon "Follows you" and personal notes | S-M | Computed locally from what this site has seen |
| 2 | **Rich profiles** (already ruled MU7, MU19), plus a "four favourites" featured shelf. | Letterboxd, Are.na, Mastodon profiles | M | Fields and pinned federate; shelf and layout local |
| 3 | **Curated personal theming:** accent, header style and font pairing from sets that pass contrast. Expression without Myspace chaos. | Tumblr themes, SpaceHey (as a warning) | M | Local |
| 4 | **Opt-in, human presence:** a status line ("reading, slow to reply this week") and an optional "around today" dot. Never last-seen times, public typing indicators or read receipts. | Slack/Discord status; research on status indicators as surveillance | S | Status can be a profile field |

### B. Conversation shape

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 5 | **Threads that read as conversations.** OP and moderator marks, and "replying to @x" when a reply is deep or out of order. Collapsed branches as "3 more replies from [avatars]". "Continue this thread" past level 5 instead of slivers of indentation. | Reddit, Phanpy | M | Yes |
| 6 | **Self-threads and conversation grouping** in Microblog mode. An author's consecutive replies to themselves become one card ("1/5 · Read thread"); a timeline conversation folds to its root, the post you follow, and the newest reply. Post actions appear on focus or hover, which encourages a pause. | Phanpy, Ivory, Elk, Bluesky | M | Yes, from `inReplyTo` |
| 7 | **Read before you reply.** Replying from a timeline opens the conversation above the composer. Boosting a link you haven't opened shows an inline "you haven't opened this link". | Twitter's read-before-retweet test (+40% opens, Twitter's figure), Bluesky | S | Local |
| 8 | **Authors host their own threads:** hide a reply (behind a "hidden replies" link), detach a quote, restrict replies to followers, mentioned people or members. | Bluesky (2024-25), Mastodon quote consent | M | Advisory on other software (interaction policy FEP is a draft); the UI says so honestly |

### C. Recognition and reciprocity

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 9 | **"Liked by the author" and "Author replied" marks** on replies, with a notification to the replier. | YouTube creator hearts (evidence above) | S | Yes: it is the author's ordinary `Like` |
| 10 | **Grouped, people-first notifications:** "Ana, Ben and 3 others replied to your post about lathes". Replies, mentions and first-time interactions above likes, plus a "people I follow" filter. | Phanpy, Mastodon 4.3, Bluesky | M | Local |
| 11 | **Quiet friends lane:** a tab of people you follow who post rarely, so heavy posters don't bury them. | Bluesky community "Quiet Posters" feed | S-M | Local |

### D. Belonging in communities

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 12 | **Newcomer path.** A "new here" chip for a member's first two weeks or first five posts, which they can opt out of. The community's guidelines shown in the composer. An interests step at signup. | Discord new-member badge and Server Guide; PieFed's interest wizard | S-M | Exact for local users, approximate for remote |
| 13 | **Community identity:** moderator tokens (ruled MU8), a "regulars" strip (most reciprocal this month, never top karma), and scheduled recurring threads ("Weekly show and tell"). | Reddit megathreads, Substack scheduled threads | M | Strip and theme local; recurring threads are ordinary posts |
| 14 | **Lounge:** an optional chronological chit-chat thread per community, separate from ranked posts, with a "new since your last visit" divider. | Substack Chat, Discord channels | M-L | As a pinned federated post (works everywhere), or local real-time |

### E. One identity across the three modes

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 15 | **One identity, three lenses.** A profile has Posts, Discussions and Videos/Episodes tabs. Following a PeerTube channel or a Castopod show sits beside following people and communities. Each mode remembers its own position and filters, and keeps the same landmarks. | Tumblr, Mastodon profile tabs | L (this is the project's framing) | Yes |
| 16 | **Tube comments that point at moments:** clickable timestamps ("2:14") seek the player, chapters, a pinned author reply, and an episode's fediverse replies shown as its comments. | YouTube, Castopod | M | Yes |
| 17 | **Starter packs:** people and communities to follow, curated by users and moderators, with follow-all. | Bluesky starter packs, Mastodon featured | S-M | The follows are ordinary federated follows |

### F. Calm by design

| # | Idea | Prior art | Cost | Fed. |
|---|---|---|---|---|
| 18 | **Quiet vanity numbers.** Like and boost counts on other people's posts hidden by default, with a setting to show them. Reply counts kept, because they invite joining in. Follower counts on profiles only. In Community mode, the score shows after you vote, or on focus or hover. | Cohost, Are.na, Instagram's hidden-likes test | S | Local display |
| 19 | **Timelines that end.** Chronological Following by default, "You're caught up, since 9:12" at the last-seen point, paged older posts, and no video autoplay by default. | Cohost, Instagram "all caught up" | S | Local |

**Best impact for the cost:** 9, 11, 10, 5 and 18. Together they make reciprocity visible and keep metrics from
dominating, which is what the evidence ties to belonging.

**Owner decision needed on 18:** hiding counts is a deliberate break from Lemmy and Reddit norms in Community mode.
The softer variant is to hide counts in Microblog mode only.

## 3. Anti-patterns to rule out

- **Gamification:** streaks, achievements, karma leaderboards. They erode intrinsic motivation, and the badges inflate.
- **Presence that watches people:** last-seen times, typing indicators and read receipts in public spaces.
- **Bait notifications:** "X and 40 others liked…", "people you may know", re-engagement email.
- **Rankings and quoting that reward outrage:** engagement-ranked trending, frictionless quote-dunking.
- **Feeds with no end:** infinite scroll or autoplay with no end state. This is also an accessibility problem (MU13).
- **Red dots everywhere:** a badge count only for direct replies and mentions.
- **Confirmshaming and buried settings.**
- **Raw custom CSS** (already ruled out, MU4).
- **Verification you can't trust:** only show rel=me links this site verified itself, never a tick that looks like an
  authority mark.

## 4. What reads as "dated" today

- Stock Bootstrap buttons, navbars and cards with no typographic identity.
- Tiny grey metadata crammed on one line, and absolute timestamps.
- Avatars missing or 16-20 px: the people disappear and only text and scores remain.
- Vote arrows and scores as the most prominent thing on the page.
- Sidebars of boxed widgets, and dividers where spacing would do.
- Every action a blue underlined link, or icon-only toolbars with no labels.
- Fixed narrow widths on desktop, small tap targets on mobile, and "1 2 3 … 47" pagination.

## 5. Visual direction: three candidates

1. **Warm editorial.**
   - Serif or humanist headings (Fraunces, Source Serif, Literata) with a system sans for the UI.
   - An off-white surface, generous measure and spacing, large avatars at bylines, one accent.
   - Reads as thoughtful rather than a feed.
   - References: Substack posts, Letterboxd, Are.na, Cohost.
2. **Soft social app.**
   - System UI font, one centred column (about 600 px) with a collapsible left rail, 40-48 px round avatars.
   - Cards with hairline borders instead of shadows, labelled action rows, a pill mode switch.
   - What people arriving from the incumbents expect.
   - References: Bluesky, Threads, Phanpy, Ivory.
3. **Expressive front doors.**
   - Profiles and community headers carry a bold accent, a banner, a display font from a curated set and a featured
     shelf. Reading surfaces stay neutral.
   - References: Tumblr themes, Cohost's playfulness, Letterboxd's four favourites.

**Recommendation:**
- **Base system:** 2.
- **Long-form and Community mode typography:** 1.
- **Profile and community front doors only:** 3.
- **One token set** throughout, so user and moderator themes plug in and contrast is validated in one place.
- **Tube mode:** a dark-first variant of the same tokens, with large thumbnails and the channel's avatar always
  visible.

**Next step:** mockups of each mode's home, a thread or watch page, and a profile in the recommended direction
(light, dark, and with a community theme applied) before P1 templates. Done 2026-11-30: see §5.1.

### 5.1 Mockups (2026-11-30)

The sources are in `2026-11-30-modern-ui-mockups/`: one `.dc.html` file per screen, and `canvas.json` for the
layout. They are design-canvas files, not templates. They show the recommended mix of directions 1-3. People, posts
and domains are invented, and every domain is under `example.*`.

| Screen | What it shows | Ideas |
|---|---|---|
| `Main` Microblog home | Left rail with the mode switch, a Following timeline, a self-thread card, a folded conversation, a community discussion surfaced in Microblog, a caught-up divider, and a quiet friends lane. Tweaks: light or dark, and counts shown or hidden. | 6, 11, 18, 19, MU3 |
| `Mobile` phone home | The mode switch under the header and a bottom tab bar, with 44 px targets. | MU13 |
| `Notifications` | Grouped conversations first, then first interactions ("New to you"), then likes and boosts with no badge. | 9, 10 |
| `Community` front door | Moderator banner, accent and display font (Tweak: accent), the merged-view line, tabs including Lounge, a weekly thread, a newcomer chip, regulars, and rules. Votes appear without scores. | 12, 13, 14, 18, MU8, MU17 |
| `Thread` | Editorial serif post body, the community's guidelines in the composer, OP and moderator marks, "Liked by Hana", a collapsed branch, "Continue this thread", and a "replying to" quote. | 5, 7, 9, 12 |
| `Profile` | Banner, relationship chips, private note, status line, a four-favourites shelf, Posts / Discussions / Videos tabs, a pinned post, fields with "Checked by this site", and follower counts on the profile only. Tweak: accent. | 1, 2, 3, 4, 15, MU7 |
| `Tube` watch page | Dark first. Chapter segments on the scrubber, a chapter list, clickable timestamps in comments, a pinned author reply, fediverse comments, up next from channels and shows you follow, and autoplay off. | 16, 19, MU3 |
| `Customizer` | Colour tokens with live WCAG results, a failing pair that blocks Publish and offers the nearest passing shade, a curated heading font, the opening mode, and a live preview (desktop or phone; light, dark or reader high contrast). | MU4, MU8, MU13 |

Owner rulings on the mockups (2026-11-30; recorded as MU22-MU26 in the design spec):
- The mockups are the direction (MU22).
- Idea 18 in Community mode: scores are an admin setting, shown by default (MU23).
- The mode switch stays a pill (MU24).
- Lounge (idea 14) is a future feature, live chat over XMPP or IRCv3 to be researched (MU25).
- Regulars rank by karma, not reciprocity (MU26). This overrides idea 13 and the "karma leaderboards" anti-pattern
  (§3) for that strip.
