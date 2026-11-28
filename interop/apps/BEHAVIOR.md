# Client-app behavior matrix

Written by `python3 -m interop.apps.report` from `matrix.json` and `features.json`; do not edit by hand. The gate (`python3 -m interop.apps.matrix`, after `interop/run.sh apps`) passes only when every app does what this says, so it is what the newest release of each app did in the last passing run.

Each family has two tables. **What each app does** lists the steps the harness drives every app of the family through, through the app's own screens. **What each app reaches** lists PieFed's features and whether the app can use them: yes (every step that reaches it passes), yes* (those that ran pass, but some have not run yet), partly (some pass, others cannot), no (none can, or the family cannot reach it at all), or untested (no step that reaches it has run yet). The notes under each family give the reason for every outcome that is not yes, blocked or untested.

| Outcome | Meaning |
|---|---|
| yes | the app does it against PieFed, and PieFed has the result |
| FAILS | a known failure, a bug to fix |
| gap | the app has the feature, but PieFed does not serve the API it uses yet |
| n/a | the app has no such feature |
| can't test | the app has it, but the harness cannot drive it (see the note) |
| untested | no driver for this step yet |
| blocked | not tried, because a step it needs did not pass |

## Forums and communities (Lemmy apps)

### What each app does

| Step | blorp-web | jerboa-android | photon-web | summit-android | thunder-android | voyager-android | voyager-web |
|---|---|---|---|---|---|---|---|
| Sign in | yes | yes | yes | yes | yes | yes | yes |
| Open a community and see its posts | yes | untested | yes | untested | untested | untested | yes |
| See your communities' posts in your home feed | untested | yes | yes | untested | untested | untested | yes |
| Find a post with search | untested | untested | yes | yes | yes | yes | yes |
| Comment on a post | yes | yes | yes | yes | yes | yes | yes |
| Reply to a comment | yes | untested | yes | untested | untested | untested | yes |
| Upvote a post | yes | untested | yes | untested | untested | untested | yes |
| Upvote a comment | yes | untested | yes | untested | untested | untested | yes |
| Save a post | yes | untested | yes | untested | untested | untested | yes |
| Write a text post | yes | untested | yes | untested | untested | untested | yes |
| Share a link | yes | untested | yes | untested | untested | untested | yes |
| Post an image | yes | untested | yes | untested | untested | untested | yes |
| Choose a post's language | untested | untested | yes | untested | untested | untested | untested |
| Edit your post | untested | blocked | yes | blocked | blocked | blocked | untested |
| Delete your post | untested | blocked | yes | blocked | blocked | blocked | untested |
| Edit your comment | yes | untested | yes | untested | untested | untested | yes |
| Delete your comment | yes | untested | yes | untested | untested | untested | yes |
| Find a community with search | untested | untested | yes | untested | untested | untested | yes |
| Join a community | yes | untested | yes | untested | untested | untested | yes |
| Leave a community | yes | blocked | yes | blocked | blocked | blocked | yes |
| Open someone's profile | yes | untested | yes | untested | untested | untested | yes |
| Edit your profile | untested | untested | yes | untested | untested | untested | untested |
| Follow a person | untested | untested | n/a | untested | untested | untested | n/a |
| See replies in your inbox | yes | untested | yes | untested | untested | untested | yes |
| Read a private message | untested | untested | yes | untested | untested | untested | yes |
| Send a private message | untested | untested | yes | untested | untested | untested | yes |
| Block a person | yes | untested | yes | untested | untested | untested | yes |
| Block a community | yes | untested | yes | untested | untested | untested | yes |
| Report a post | untested | untested | yes | untested | untested | untested | yes |
| Vote in a poll | yes | untested | yes | untested | untested | untested | n/a |
| View an image gallery | n/a | untested | n/a | untested | untested | untested | n/a |
| See a post behind its NSFW warning | yes | untested | yes | untested | untested | untested | untested |
| View an event | n/a | untested | yes | untested | untested | untested | n/a |
| See a post's flair | yes | untested | yes | untested | untested | untested | yes |
| Browse a feed | untested | untested | yes | untested | untested | untested | n/a |
| Browse a topic | untested | untested | yes | untested | untested | untested | n/a |
| Remove a post as a moderator | untested | untested | yes | untested | untested | untested | yes |

### What each app reaches of PieFed

| Feature | blorp-web | jerboa-android | photon-web | summit-android | thunder-android | voyager-android | voyager-web |
|---|---|---|---|---|---|---|---|
| Your account | yes | yes | yes | yes | yes | yes | yes |
| Communities | yes* | yes* | yes | untested | untested | untested | yes |
| Posts | yes* | yes* | yes | untested | untested | untested | yes |
| Comments | yes | yes* | yes | yes* | yes* | yes* | yes |
| Votes and likes | yes | untested | yes | untested | untested | untested | yes |
| Boosts | no | no | no | no | no | no | no |
| Saved posts and bookmarks | yes | untested | yes | untested | untested | untested | yes |
| Search | untested | untested | yes | yes* | yes* | yes* | yes |
| Images and galleries | partly | untested | partly | untested | untested | untested | partly |
| Editing and deleting | yes* | untested | yes | untested | untested | untested | yes* |
| Profiles | yes* | untested | yes | untested | untested | untested | yes* |
| Following people | untested | untested | no | untested | untested | untested | no |
| Notifications | yes | untested | yes | untested | untested | untested | yes |
| Private messages | untested | untested | yes | untested | untested | untested | yes |
| Blocking and muting | yes | untested | yes | untested | untested | untested | yes |
| Keyword filters | no | no | no | no | no | no | no |
| Reports | untested | untested | yes | untested | untested | untested | yes |
| Polls | yes | untested | yes | untested | untested | untested | no |
| Events | no | untested | yes | untested | untested | untested | no |
| Microblogs | no | no | no | no | no | no | no |
| Followers-only posts | no | no | no | no | no | no | no |
| Content warnings and NSFW | yes | untested | yes | untested | untested | untested | untested |
| Quote posts | no | no | no | no | no | no | no |
| Post languages | untested | untested | yes | untested | untested | untested | untested |
| Hashtags | no | no | no | no | no | no | no |
| Post flair | yes | untested | yes | untested | untested | untested | yes |
| Feeds | untested | untested | yes | untested | untested | untested | no |
| Topics | untested | untested | yes | untested | untested | untested | no |
| Stories | no | no | no | no | no | no | no |
| Video channels | no | no | no | no | no | no | no |
| Podcasts | no | no | no | no | no | no | no |
| Moderation | untested | untested | yes | untested | untested | untested | yes |
| Push notifications | no | no | no | no | no | no | no |
| Scheduled posts | no | no | no | no | no | no | no |
| Community wikis | no | no | no | no | no | no | no |
| Live view | no | no | no | no | no | no | no |
| Connected accounts | no | no | no | no | no | no | no |
| Themes | no | no | no | no | no | no | no |

### Notes

- Boosts: no app of the family reaches it: the Lemmy API has no boosts: a community's posts reach its members without them.
- Keyword filters: no app of the family reaches it: the Lemmy API has no keyword filters; apps that filter keywords do it on the phone.
- Microblogs: no app of the family reaches it: microblog posts show as posts in a community of their own; the Lemmy API cannot write one to a profile.
- Followers-only posts: no app of the family reaches it: the Lemmy API has no post visibility, so a followers-only post cannot be written.
- Quote posts: no app of the family reaches it: the Lemmy API has no quote posts.
- Hashtags: no app of the family reaches it: the Lemmy API has no hashtags.
- Stories: no app of the family reaches it: stories are a Pixelfed feature.
- Video channels: no app of the family reaches it: videos show as ordinary posts; uploads and renditions are reached through PeerTube apps and the website.
- Podcasts: no app of the family reaches it: episodes show as ordinary posts; subscribing and sync are reached through podcast players.
- Push notifications: no app of the family reaches it: Lemmy apps check for notifications while they are open, or through their own push services.
- Scheduled posts: no app of the family reaches it: the Lemmy API has no scheduled posts.
- Community wikis: no app of the family reaches it: the Lemmy API has no wikis.
- Live view: no app of the family reaches it: a feature of the website's pages.
- Connected accounts: no app of the family reaches it: set up on the website.
- Themes: no app of the family reaches it: a feature of the website.
- **blorp-web**:
  - View an image gallery: n/a, Blorp shows a gallery as a link to its page on the site, with the first picture
  - View an event: n/a, Blorp shows an event as an ordinary post, without its date
- **photon-web**:
  - Follow a person: n/a, Photon has no way to follow a person
  - View an image gallery: n/a, Photon shows a gallery as a link to its page on the site, with the first picture
- **voyager-web**:
  - Follow a person: n/a, Voyager has no way to follow a person
  - Vote in a poll: n/a, Voyager has no poll view: a poll shows as an ordinary post
  - View an image gallery: n/a, Voyager shows a gallery as a link to its page on the site, with the first picture
  - View an event: n/a, Voyager shows an event as an ordinary post, without its date
  - Browse a feed: n/a, Voyager doesn't show this site's feeds
  - Browse a topic: n/a, Voyager doesn't show this site's topics

## Microblogging (Mastodon apps)

### What each app does

| Step | elk-web | fedilab-android | mastodon-android | moshidon-android | phanpy-web | tusky-android |
|---|---|---|---|---|---|---|
| Sign in | yes | yes | yes | yes | yes | yes |
| See posts from people you follow | yes | untested | untested | untested | yes | untested |
| Open a community as a list | yes | untested | untested | untested | yes | untested |
| Find a post with search | yes | yes | yes | yes | yes | yes |
| Open a post and its replies | yes | untested | untested | untested | yes | untested |
| Reply to a post | yes | yes | yes | yes | yes | yes |
| Favourite a post | yes | untested | untested | untested | yes | untested |
| Boost a post | yes | untested | untested | untested | yes | untested |
| Bookmark a post | yes | untested | untested | untested | yes | untested |
| Write a microblog post | yes | untested | untested | untested | yes | untested |
| Post to a community | yes | untested | untested | untested | yes | untested |
| Post a photo | yes | untested | untested | untested | yes | untested |
| Post with a content warning | yes | untested | untested | untested | yes | untested |
| Post to followers only | yes | untested | untested | untested | yes | untested |
| Choose a post's language | yes | untested | untested | untested | yes | untested |
| Create a poll | gap | untested | untested | untested | gap | untested |
| Edit your post | yes | blocked | blocked | blocked | yes | blocked |
| Delete your post | yes | blocked | blocked | blocked | yes | blocked |
| Open someone's profile | yes | untested | untested | untested | yes | untested |
| Edit your profile | untested | untested | untested | untested | untested | untested |
| Follow a person | yes | untested | untested | untested | yes | untested |
| Unfollow a person | yes | blocked | blocked | blocked | yes | blocked |
| See your notifications | yes | untested | untested | untested | yes | untested |
| Browse a hashtag | yes | untested | untested | untested | yes | untested |
| Mute a person | yes | untested | untested | untested | yes | untested |
| Block a person | yes | untested | untested | untested | yes | untested |
| Add a keyword filter | untested | untested | untested | untested | untested | untested |
| Report a post | gap | untested | untested | untested | gap | untested |
| Send a direct message | gap | untested | untested | untested | gap | untested |
| See a quote post | untested | untested | untested | untested | untested | untested |
| Turn on push notifications | can't test | untested | untested | untested | can't test | untested |

### What each app reaches of PieFed

| Feature | elk-web | fedilab-android | mastodon-android | moshidon-android | phanpy-web | tusky-android |
|---|---|---|---|---|---|---|
| Your account | yes | yes | yes | yes | yes | yes |
| Communities | yes | untested | untested | untested | yes | untested |
| Posts | yes | untested | untested | untested | yes | untested |
| Comments | yes | yes* | yes* | yes* | yes | yes* |
| Votes and likes | yes | untested | untested | untested | yes | untested |
| Boosts | yes | untested | untested | untested | yes | untested |
| Saved posts and bookmarks | yes | untested | untested | untested | yes | untested |
| Search | yes | yes | yes | yes | yes | yes |
| Images and galleries | yes | untested | untested | untested | yes | untested |
| Editing and deleting | yes | untested | untested | untested | yes | untested |
| Profiles | yes* | untested | untested | untested | yes* | untested |
| Following people | yes | untested | untested | untested | yes | untested |
| Notifications | yes | untested | untested | untested | yes | untested |
| Private messages | no | untested | untested | untested | no | untested |
| Blocking and muting | yes | untested | untested | untested | yes | untested |
| Keyword filters | untested | untested | untested | untested | untested | untested |
| Reports | no | untested | untested | untested | no | untested |
| Polls | no | untested | untested | untested | no | untested |
| Events | no | no | no | no | no | no |
| Microblogs | yes | untested | untested | untested | yes | untested |
| Followers-only posts | yes | untested | untested | untested | yes | untested |
| Content warnings and NSFW | yes | untested | untested | untested | yes | untested |
| Quote posts | untested | untested | untested | untested | untested | untested |
| Post languages | yes | untested | untested | untested | yes | untested |
| Hashtags | yes | untested | untested | untested | yes | untested |
| Post flair | no | no | no | no | no | no |
| Feeds | no | no | no | no | no | no |
| Topics | no | no | no | no | no | no |
| Stories | no | no | no | no | no | no |
| Video channels | no | no | no | no | no | no |
| Podcasts | no | no | no | no | no | no |
| Moderation | no | no | no | no | no | no |
| Push notifications | untested | untested | untested | untested | untested | untested |
| Scheduled posts | no | no | no | no | no | no |
| Community wikis | no | no | no | no | no | no |
| Live view | no | no | no | no | no | no |
| Connected accounts | no | no | no | no | no | no |
| Themes | no | no | no | no | no | no |

### Notes

- Events: no app of the family reaches it: the Mastodon API has no events: an event shows as an ordinary post.
- Post flair: no app of the family reaches it: the Mastodon API has no flair.
- Feeds: no app of the family reaches it: the Mastodon API has nothing like a feed of communities.
- Topics: no app of the family reaches it: the Mastodon API has no topics.
- Stories: no app of the family reaches it: stories are a Pixelfed feature.
- Video channels: no app of the family reaches it: videos show as posts with a video attached; uploads to a video channel are reached through PeerTube apps and the website.
- Podcasts: no app of the family reaches it: episodes show as posts with audio attached; subscribing and sync are reached through podcast players.
- Moderation: no app of the family reaches it: the Mastodon API's moderation screens are for server admins, which this site does not offer to apps.
- Scheduled posts: no app of the family reaches it: scheduled posts are made on the website.
- Community wikis: no app of the family reaches it: the Mastodon API has no wikis.
- Live view: no app of the family reaches it: a feature of the website's pages.
- Connected accounts: no app of the family reaches it: set up on the website.
- Themes: no app of the family reaches it: a feature of the website.
- **elk-web**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - Turn on push notifications: can't test, a browser's push notifications go through its maker's push service, which the harness cannot reach
- **phanpy-web**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - Turn on push notifications: can't test, a browser's push notifications go through its maker's push service, which the harness cannot reach

## Photos (Pixelfed apps)

### What each app does

| Step | pixeldroid-android | pixelfed-android |
|---|---|---|
| Sign in | yes | yes |
| Open someone's photo | yes | yes |
| See photos from people you follow | untested | untested |
| Post a photo | yes | yes |
| Post several photos at once | untested | untested |
| Post a sensitive photo | untested | untested |
| Like a photo | untested | untested |
| Comment on a photo | untested | untested |
| Bookmark a photo | untested | untested |
| Share a photo | untested | untested |
| Browse a hashtag | untested | untested |
| Post a photo to followers only | untested | untested |
| Delete your photo | untested | untested |
| Block a person | untested | untested |
| Report a photo | untested | untested |
| Follow a person | untested | untested |
| See your notifications | untested | untested |
| Send a direct message | untested | yes |
| Read a reply | blocked | yes |
| Send a photo in a message | blocked | yes |
| Watch a story | untested | yes |
| Publish a story | yes | untested |
| Browse trending photos | untested | untested |
| Edit your profile | untested | untested |

### What each app reaches of PieFed

| Feature | pixeldroid-android | pixelfed-android |
|---|---|---|
| Your account | yes | yes |
| Communities | no | no |
| Posts | no | no |
| Comments | untested | untested |
| Votes and likes | untested | untested |
| Boosts | untested | untested |
| Saved posts and bookmarks | untested | untested |
| Search | untested | untested |
| Images and galleries | yes* | yes* |
| Editing and deleting | untested | untested |
| Profiles | yes* | yes* |
| Following people | untested | untested |
| Notifications | untested | untested |
| Private messages | untested | yes |
| Blocking and muting | untested | untested |
| Keyword filters | no | no |
| Reports | untested | untested |
| Polls | no | no |
| Events | no | no |
| Microblogs | yes | yes |
| Followers-only posts | untested | untested |
| Content warnings and NSFW | untested | untested |
| Quote posts | no | no |
| Post languages | no | no |
| Hashtags | untested | untested |
| Post flair | no | no |
| Feeds | no | no |
| Topics | no | no |
| Stories | yes* | yes* |
| Video channels | no | no |
| Podcasts | no | no |
| Moderation | no | no |
| Push notifications | no | no |
| Scheduled posts | no | no |
| Community wikis | no | no |
| Live view | no | no |
| Connected accounts | no | no |
| Themes | no | no |

### Notes

- Communities: no app of the family reaches it: Pixelfed apps have no communities: they show people and their photos.
- Posts: no app of the family reaches it: text and link posts without a picture don't show in Pixelfed apps.
- Keyword filters: no app of the family reaches it: Pixelfed apps have no keyword filters.
- Polls: no app of the family reaches it: Pixelfed apps have no polls.
- Events: no app of the family reaches it: Pixelfed apps have no events.
- Quote posts: no app of the family reaches it: Pixelfed apps have no quote posts.
- Post languages: no app of the family reaches it: Pixelfed apps don't set a post's language.
- Post flair: no app of the family reaches it: Pixelfed apps have no flair.
- Feeds: no app of the family reaches it: Pixelfed apps have nothing like a feed of communities.
- Topics: no app of the family reaches it: Pixelfed apps have no topics.
- Video channels: no app of the family reaches it: video uploads are reached through PeerTube apps and the website.
- Podcasts: no app of the family reaches it: podcasts are reached through podcast players.
- Moderation: no app of the family reaches it: Pixelfed apps have no community moderation.
- Push notifications: no app of the family reaches it: Pixelfed's app uses Pixelfed's own push service, which this site does not run.
- Scheduled posts: no app of the family reaches it: scheduled posts are made on the website.
- Community wikis: no app of the family reaches it: Pixelfed apps have no wikis.
- Live view: no app of the family reaches it: a feature of the website's pages.
- Connected accounts: no app of the family reaches it: set up on the website.
- Themes: no app of the family reaches it: a feature of the website.

## Video (PeerTube apps)

### What each app does

| Step | newpipe-android | p2play-android | peertube-android |
|---|---|---|---|
| Add this site and see its videos | yes | yes | yes |
| Sign in | n/a | yes | yes |
| Play a video | yes | untested | untested |
| Choose a video quality | yes | blocked | blocked |
| Search for videos | untested | untested | untested |
| Open a channel | untested | untested | untested |
| Open an uploader's account | untested | untested | untested |
| Block an account | n/a | untested | untested |
| Comment on a video | n/a | yes | yes |
| Like a video | n/a | untested | untested |
| Subscribe to a channel | n/a | untested | untested |
| Unsubscribe from a channel | n/a | blocked | blocked |
| Upload a video | n/a | n/a | yes |
| Edit your video | n/a | n/a | untested |
| Delete your video | n/a | n/a | untested |
| Set a video's language, tags and NSFW flag | n/a | n/a | untested |
| Add a video to a playlist | n/a | untested | untested |
| See your watch history | n/a | untested | untested |
| See your notifications | n/a | untested | untested |
| Report a video | n/a | untested | untested |

### What each app reaches of PieFed

| Feature | newpipe-android | p2play-android | peertube-android |
|---|---|---|---|
| Your account | no | yes | yes |
| Communities | no | untested | untested |
| Posts | no | no | no |
| Comments | no | yes | yes |
| Votes and likes | no | untested | untested |
| Boosts | no | no | no |
| Saved posts and bookmarks | no | untested | untested |
| Search | untested | untested | untested |
| Images and galleries | no | no | no |
| Editing and deleting | no | no | untested |
| Profiles | untested | untested | untested |
| Following people | no | no | no |
| Notifications | no | untested | untested |
| Private messages | no | no | no |
| Blocking and muting | no | untested | untested |
| Keyword filters | no | no | no |
| Reports | no | untested | untested |
| Polls | no | no | no |
| Events | no | no | no |
| Microblogs | no | no | no |
| Followers-only posts | no | no | no |
| Content warnings and NSFW | no | no | untested |
| Quote posts | no | no | no |
| Post languages | no | no | untested |
| Hashtags | no | no | untested |
| Post flair | no | no | no |
| Feeds | no | no | no |
| Topics | no | no | no |
| Stories | no | no | no |
| Video channels | partly | partly | yes* |
| Podcasts | no | no | no |
| Moderation | no | no | no |
| Push notifications | no | no | no |
| Scheduled posts | no | no | no |
| Community wikis | no | no | no |
| Live view | no | no | no |
| Connected accounts | no | no | no |
| Themes | no | no | no |

### Notes

- Posts: no app of the family reaches it: PeerTube apps show only videos.
- Boosts: no app of the family reaches it: PeerTube apps have no boosts.
- Images and galleries: no app of the family reaches it: PeerTube apps show only videos.
- Following people: no app of the family reaches it: PeerTube apps follow channels, not people.
- Private messages: no app of the family reaches it: PeerTube apps have no private messages.
- Keyword filters: no app of the family reaches it: PeerTube apps have no keyword filters.
- Polls: no app of the family reaches it: PeerTube apps have no polls.
- Events: no app of the family reaches it: PeerTube apps have no events.
- Microblogs: no app of the family reaches it: PeerTube apps show only videos.
- Followers-only posts: no app of the family reaches it: PeerTube apps have no followers-only videos.
- Quote posts: no app of the family reaches it: PeerTube apps have no quote posts.
- Post flair: no app of the family reaches it: PeerTube apps have no flair.
- Feeds: no app of the family reaches it: PeerTube apps have nothing like a feed of communities.
- Topics: no app of the family reaches it: PeerTube apps have no topics.
- Stories: no app of the family reaches it: stories are a Pixelfed feature.
- Podcasts: no app of the family reaches it: podcasts are reached through podcast players.
- Moderation: no app of the family reaches it: PeerTube apps' moderation is for a PeerTube server's admins.
- Push notifications: no app of the family reaches it: PeerTube apps check for notifications while they are open.
- Scheduled posts: no app of the family reaches it: scheduled posts are made on the website.
- Community wikis: no app of the family reaches it: PeerTube apps have no wikis.
- Live view: no app of the family reaches it: a feature of the website's pages.
- Connected accounts: no app of the family reaches it: set up on the website.
- Themes: no app of the family reaches it: a feature of the website.
- **newpipe-android**:
  - Sign in: n/a, NewPipe has no accounts: it only browses
  - Block an account: n/a, NewPipe has no accounts: it only browses
  - Comment on a video: n/a, NewPipe has no accounts: it only browses
  - Like a video: n/a, NewPipe has no accounts: it only browses
  - Subscribe to a channel: n/a, NewPipe has no accounts: it only browses
  - Unsubscribe from a channel: n/a, NewPipe has no accounts: it only browses
  - Upload a video: n/a, NewPipe has no accounts: it only browses
  - Edit your video: n/a, NewPipe has no accounts: it only browses
  - Delete your video: n/a, NewPipe has no accounts: it only browses
  - Set a video's language, tags and NSFW flag: n/a, NewPipe has no accounts: it only browses
  - Add a video to a playlist: n/a, NewPipe has no accounts: it only browses
  - See your watch history: n/a, NewPipe has no accounts: it only browses
  - See your notifications: n/a, NewPipe has no accounts: it only browses
  - Report a video: n/a, NewPipe has no accounts: it only browses
- **p2play-android**:
  - Upload a video: n/a, P2Play cannot upload
  - Edit your video: n/a, P2Play cannot upload
  - Delete your video: n/a, P2Play cannot upload
  - Set a video's language, tags and NSFW flag: n/a, P2Play cannot upload

## Podcasts (podcast players)

### What each app does

| Step | antennapod-android | pocketcasts-android | podcastaddict-android |
|---|---|---|---|
| Sign in to sync | yes | can't test | can't test |
| Subscribe to a podcast | yes | can't test | can't test |
| See an episode's details | untested | yes | yes |
| Play an episode | untested | blocked | blocked |
| Sync your subscriptions | yes | blocked | blocked |
| Sync what you played | blocked | blocked | blocked |

### What each app reaches of PieFed

| Feature | antennapod-android | pocketcasts-android | podcastaddict-android |
|---|---|---|---|
| Your account | yes | untested | untested |
| Communities | yes | untested | untested |
| Posts | no | no | no |
| Comments | no | no | no |
| Votes and likes | no | no | no |
| Boosts | no | no | no |
| Saved posts and bookmarks | no | no | no |
| Search | no | no | no |
| Images and galleries | no | no | no |
| Editing and deleting | no | no | no |
| Profiles | no | no | no |
| Following people | no | no | no |
| Notifications | no | no | no |
| Private messages | no | no | no |
| Blocking and muting | no | no | no |
| Keyword filters | no | no | no |
| Reports | no | no | no |
| Polls | no | no | no |
| Events | no | no | no |
| Microblogs | no | no | no |
| Followers-only posts | no | no | no |
| Content warnings and NSFW | no | no | no |
| Quote posts | no | no | no |
| Post languages | no | no | no |
| Hashtags | no | no | no |
| Post flair | no | no | no |
| Feeds | no | no | no |
| Topics | no | no | no |
| Stories | no | no | no |
| Video channels | no | no | no |
| Podcasts | yes* | yes* | yes* |
| Moderation | no | no | no |
| Push notifications | no | no | no |
| Scheduled posts | no | no | no |
| Community wikis | no | no | no |
| Live view | no | no | no |
| Connected accounts | no | no | no |
| Themes | no | no | no |

### Notes

- Posts: no app of the family reaches it: podcast players show only episodes.
- Comments: no app of the family reaches it: podcast players don't comment.
- Votes and likes: no app of the family reaches it: podcast players don't vote.
- Boosts: no app of the family reaches it: podcast players don't boost.
- Saved posts and bookmarks: no app of the family reaches it: podcast players keep their own queue and favourites on the phone.
- Search: no app of the family reaches it: podcast players search their own directories, not this site.
- Images and galleries: no app of the family reaches it: podcast players show only episodes.
- Editing and deleting: no app of the family reaches it: podcast players don't publish.
- Profiles: no app of the family reaches it: podcast players have no profiles.
- Following people: no app of the family reaches it: podcast players have no people to follow.
- Notifications: no app of the family reaches it: podcast players check feeds for new episodes themselves.
- Private messages: no app of the family reaches it: podcast players have no messages.
- Blocking and muting: no app of the family reaches it: podcast players have no blocks.
- Keyword filters: no app of the family reaches it: podcast players have no keyword filters.
- Reports: no app of the family reaches it: podcast players have no reports.
- Polls: no app of the family reaches it: podcast players have no polls.
- Events: no app of the family reaches it: podcast players have no events.
- Microblogs: no app of the family reaches it: podcast players show only episodes.
- Followers-only posts: no app of the family reaches it: podcast players show only episodes.
- Content warnings and NSFW: no app of the family reaches it: podcast players show only episodes.
- Quote posts: no app of the family reaches it: podcast players show only episodes.
- Post languages: no app of the family reaches it: podcast players show only episodes.
- Hashtags: no app of the family reaches it: podcast players show only episodes.
- Post flair: no app of the family reaches it: podcast players show only episodes.
- Feeds: no app of the family reaches it: podcast players subscribe to one podcast at a time.
- Topics: no app of the family reaches it: podcast players show only episodes.
- Stories: no app of the family reaches it: podcast players show only episodes.
- Video channels: no app of the family reaches it: video podcasts are not tested here.
- Moderation: no app of the family reaches it: podcast players have no moderation.
- Push notifications: no app of the family reaches it: podcast players check feeds for new episodes themselves.
- Scheduled posts: no app of the family reaches it: podcast players don't publish.
- Community wikis: no app of the family reaches it: podcast players have no wikis.
- Live view: no app of the family reaches it: a feature of the website's pages.
- Connected accounts: no app of the family reaches it: set up on the website.
- Themes: no app of the family reaches it: a feature of the website.
- **pocketcasts-android**:
  - Sign in to sync: can't test, Pocket Casts fetches feeds on its own servers, which cannot reach the harness
  - Subscribe to a podcast: can't test, Pocket Casts fetches feeds on its own servers, which cannot reach the harness
- **podcastaddict-android**:
  - Sign in to sync: can't test, Podcast Addict is published on Google Play only, which the harness cannot install from
  - Subscribe to a podcast: can't test, Podcast Addict is published on Google Play only, which the harness cannot install from
