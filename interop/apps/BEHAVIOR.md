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
| Open a community and see its posts | yes | yes | yes | yes | yes | yes | yes |
| See your communities' posts in your home feed | yes | yes | yes | yes | yes | yes | yes |
| Find a post with search | yes | yes | yes | yes | yes | yes | yes |
| Comment on a post | yes | yes | yes | yes | yes | yes | yes |
| Reply to a comment | yes | yes | yes | yes | yes | yes | yes |
| Upvote a post | yes | yes | yes | yes | yes | yes | yes |
| Upvote a comment | yes | yes | yes | yes | yes | yes | yes |
| Save a post | yes | yes | yes | yes | yes | yes | yes |
| Write a text post | yes | yes | yes | yes | yes | untested | yes |
| Share a link | yes | yes | yes | yes | yes | untested | yes |
| Post an image | yes | untested | yes | untested | untested | untested | yes |
| Choose a post's language | n/a | untested | yes | untested | untested | n/a | n/a |
| Edit your post | yes | yes | yes | yes | yes | blocked | yes |
| Delete your post | yes | yes | yes | yes | yes | blocked | yes |
| Edit your comment | yes | yes | yes | yes | yes | yes | yes |
| Delete your comment | yes | yes | yes | yes | yes | yes | yes |
| Find a community with search | yes | yes | yes | yes | yes | yes | yes |
| Join a community | yes | yes | yes | yes | yes | yes | yes |
| Leave a community | yes | yes | yes | FAILS | yes | yes | yes |
| Open someone's profile | yes | yes | yes | yes | yes | yes | yes |
| Edit your profile | yes | untested | yes | untested | untested | n/a | n/a |
| Follow a person | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| See replies in your inbox | yes | yes | yes | yes | yes | yes | yes |
| Read a private message | yes | yes | yes | yes | yes | yes | yes |
| Send a private message | yes | yes | yes | yes | untested | untested | yes |
| Block a person | yes | yes | yes | yes | yes | yes | yes |
| Block a community | yes | yes | yes | yes | yes | yes | yes |
| Report a post | yes | yes | yes | yes | yes | yes | yes |
| Vote in a poll | yes | n/a | yes | n/a | n/a | n/a | n/a |
| View an image gallery | n/a | n/a | n/a | untested | untested | n/a | n/a |
| See a post behind its NSFW warning | yes | n/a | yes | yes | yes | yes | yes |
| View an event | n/a | n/a | yes | untested | n/a | n/a | n/a |
| See a post's flair | yes | n/a | yes | yes | yes | yes | yes |
| Browse a feed | yes | n/a | yes | n/a | n/a | n/a | n/a |
| Browse a topic | n/a | n/a | yes | n/a | n/a | n/a | n/a |
| Remove a post as a moderator | yes | gap | yes | yes | yes | yes | yes |

### What each app reaches of PieFed

| Feature | blorp-web | jerboa-android | photon-web | summit-android | thunder-android | voyager-android | voyager-web |
|---|---|---|---|---|---|---|---|
| Your account | yes | yes | yes | yes | yes | yes | yes |
| Communities | yes | yes | yes | partly | yes | yes | yes |
| Posts | yes | yes | yes | yes | yes | yes* | yes |
| Comments | yes | yes | yes | yes | yes | yes | yes |
| Votes and likes | yes | yes | yes | yes | yes | yes | yes |
| Boosts | no | no | no | no | no | no | no |
| Saved posts and bookmarks | yes | yes | yes | yes | yes | yes | yes |
| Search | yes | yes | yes | yes | yes | yes | yes |
| Images and galleries | partly | no | partly | untested | untested | no | partly |
| Editing and deleting | yes | yes | yes | yes | yes | yes* | yes |
| Profiles | yes | yes* | yes | yes* | yes* | partly | partly |
| Following people | no | no | no | no | no | no | no |
| Notifications | yes | yes | yes | yes | yes | yes | yes |
| Private messages | yes | yes | yes | yes | yes* | yes* | yes |
| Blocking and muting | yes | yes | yes | yes | yes | yes | yes |
| Keyword filters | no | no | no | no | no | no | no |
| Reports | yes | yes | yes | yes | yes | yes | yes |
| Polls | yes | no | yes | no | no | no | no |
| Events | no | no | yes | untested | no | no | no |
| Microblogs | no | no | no | no | no | no | no |
| Followers-only posts | no | no | no | no | no | no | no |
| Content warnings and NSFW | yes | no | yes | yes | yes | yes | yes |
| Quote posts | no | no | no | no | no | no | no |
| Post languages | no | untested | yes | untested | untested | no | no |
| Hashtags | no | no | no | no | no | no | no |
| Post flair | yes | no | yes | yes | yes | yes | yes |
| Feeds | yes | no | yes | no | no | no | no |
| Topics | no | no | yes | no | no | no | no |
| Stories | no | no | no | no | no | no | no |
| Video channels | no | no | no | no | no | no | no |
| Podcasts | no | no | no | no | no | no | no |
| Moderation | yes | no | yes | yes | yes | yes | yes |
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
  - Choose a post's language: n/a, Blorp's composer sets no post language
  - Follow a person: n/a, Blorp has no way to follow a person
  - View an image gallery: n/a, Blorp shows a gallery as a link to its page on the site, with the first picture
  - View an event: n/a, Blorp shows an event as an ordinary post, without its date
  - Browse a topic: n/a, Blorp doesn't show this site's topics
- **jerboa-android**:
  - Follow a person: n/a, Jerboa has no way to follow a person
  - Vote in a poll: n/a, Jerboa speaks the Lemmy API, which has no polls: a poll shows as an ordinary post
  - View an image gallery: n/a, Jerboa speaks the Lemmy API, which has no galleries: a gallery shows as a link to its page
  - See a post behind its NSFW warning: n/a, Jerboa marks NSFW only by blurring a post's picture: a post shows no NSFW label
  - View an event: n/a, Jerboa speaks the Lemmy API, which has no events: an event shows as an ordinary post
  - See a post's flair: n/a, Jerboa speaks the Lemmy API, which has no flair
  - Browse a feed: n/a, Jerboa doesn't show this site's feeds (it asks no feed list)
  - Browse a topic: n/a, Jerboa doesn't show this site's topics
  - Remove a post as a moderator: gap, PieFed's Lemmy v3 API has no post removal (POST /api/v3/post/remove answers 404), which Jerboa sends
- **photon-web**:
  - Follow a person: n/a, Photon has no way to follow a person
  - View an image gallery: n/a, Photon shows a gallery as a link to its page on the site, with the first picture
- **summit-android**:
  - Leave a community: FAILS, Summit takes a community's subscription from its account's cached list, which a community joined in Summit does not reach: its page keeps offering Subscribe, so it cannot leave (Summit's CommunityFragment, accountInfoManager.subscribedCommunities)
  - Follow a person: n/a, Summit has no way to follow a person
  - Vote in a poll: n/a, Summit shows a poll as an ordinary post, with no way to vote
  - Browse a feed: n/a, Summit doesn't show this site's feeds (it asks no feed list)
  - Browse a topic: n/a, Summit doesn't show this site's topics
- **thunder-android**:
  - Follow a person: n/a, Thunder has no way to follow a person
  - Vote in a poll: n/a, Thunder shows a poll as an ordinary post, with no way to vote
  - View an event: n/a, Thunder shows an event as an ordinary post, without its date
  - Browse a feed: n/a, Thunder doesn't show this site's feeds (it asks no feed list)
  - Browse a topic: n/a, Thunder doesn't show this site's topics
- **voyager-android**:
  - Choose a post's language: n/a, Voyager's composer sets no post language
  - Edit your profile: n/a, Voyager has no way to edit a profile's bio
  - Follow a person: n/a, Voyager has no way to follow a person
  - Vote in a poll: n/a, Voyager has no poll view: a poll shows as an ordinary post
  - View an image gallery: n/a, Voyager shows a gallery as a link to its page on the site, with the first picture
  - View an event: n/a, Voyager shows an event as an ordinary post, without its date
  - Browse a feed: n/a, Voyager doesn't show this site's feeds
  - Browse a topic: n/a, Voyager doesn't show this site's topics
- **voyager-web**:
  - Choose a post's language: n/a, Voyager's composer sets no post language
  - Edit your profile: n/a, Voyager has no way to edit a profile's bio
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
| See posts from people you follow | yes | yes | yes | yes | yes | yes |
| Open a community as a list | yes | untested | untested | untested | yes | untested |
| Find a post with search | yes | yes | yes | yes | yes | yes |
| Open a post and its replies | yes | yes | yes | yes | yes | yes |
| Reply to a post | yes | yes | yes | yes | yes | yes |
| Favourite a post | yes | yes | yes | yes | yes | yes |
| Boost a post | yes | yes | yes | yes | yes | yes |
| Bookmark a post | yes | yes | yes | yes | yes | yes |
| Write a microblog post | yes | yes | yes | yes | yes | yes |
| Post to a community | yes | yes | yes | yes | yes | yes |
| Post a photo | yes | untested | yes | yes | yes | yes |
| Post with a content warning | yes | yes | yes | yes | yes | yes |
| Post to followers only | yes | yes | yes | yes | yes | yes |
| Choose a post's language | yes | untested | yes | yes | yes | yes |
| Create a poll | gap | gap | gap | gap | gap | gap |
| Edit your post | yes | yes | yes | yes | yes | yes |
| Delete your post | yes | yes | yes | yes | yes | yes |
| Open someone's profile | yes | yes | gap | yes | yes | yes |
| Edit your profile | untested | untested | yes | untested | yes | yes |
| Follow a person | yes | yes | yes | yes | yes | yes |
| Unfollow a person | yes | yes | yes | yes | yes | yes |
| See your notifications | yes | yes | yes | yes | yes | yes |
| Browse a hashtag | yes | yes | yes | yes | yes | yes |
| Mute a person | yes | yes | yes | yes | yes | yes |
| Block a person | yes | yes | yes | yes | yes | yes |
| Add a keyword filter | gap | gap | gap | gap | gap | gap |
| Report a post | gap | gap | gap | gap | gap | gap |
| Send a direct message | gap | gap | gap | gap | gap | gap |
| See a quote post | gap | gap | gap | gap | gap | gap |
| Turn on push notifications | can't test | can't test | can't test | can't test | can't test | can't test |

### What each app reaches of PieFed

| Feature | elk-web | fedilab-android | mastodon-android | moshidon-android | phanpy-web | tusky-android |
|---|---|---|---|---|---|---|
| Your account | yes | yes | yes | yes | yes | yes |
| Communities | yes | yes* | yes* | yes* | yes | yes* |
| Posts | yes | yes | yes | yes | yes | yes |
| Comments | yes | yes | yes | yes | yes | yes |
| Votes and likes | yes | yes | yes | yes | yes | yes |
| Boosts | yes | yes | yes | yes | yes | yes |
| Saved posts and bookmarks | yes | yes | yes | yes | yes | yes |
| Search | yes | yes | yes | yes | yes | yes |
| Images and galleries | yes | untested | yes | yes | yes | yes |
| Editing and deleting | yes | yes | yes | yes | yes | yes |
| Profiles | yes* | yes* | partly | yes* | yes | yes |
| Following people | yes | yes | yes | yes | yes | yes |
| Notifications | yes | yes | yes | yes | yes | yes |
| Private messages | no | no | no | no | no | no |
| Blocking and muting | yes | yes | yes | yes | yes | yes |
| Keyword filters | no | no | no | no | no | no |
| Reports | no | no | no | no | no | no |
| Polls | no | no | no | no | no | no |
| Events | no | no | no | no | no | no |
| Microblogs | yes | yes | yes | yes | yes | yes |
| Followers-only posts | yes | yes | yes | yes | yes | yes |
| Content warnings and NSFW | yes | yes | yes | yes | yes | yes |
| Quote posts | no | no | no | no | no | no |
| Post languages | yes | untested | yes | yes | yes | yes |
| Hashtags | yes | yes | yes | yes | yes | yes |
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
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, a browser's push notifications go through its maker's push service, which the harness cannot reach
- **fedilab-android**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, the app's push notifications go through Google's push service or a UnifiedPush distributor, which the harness's offline emulator cannot reach
- **mastodon-android**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Open someone's profile: gap, its profile shows "It could've been deleted" where it lists the account's posts: PieFed answers 404 to its GET /api/v1/accounts/:id/featured_tags (Moshidon, its fork, shows the posts)
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, the app's push notifications go through Google's push service or a UnifiedPush distributor, which the harness's offline emulator cannot reach
- **moshidon-android**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, the app's push notifications go through Google's push service or a UnifiedPush distributor, which the harness's offline emulator cannot reach
- **phanpy-web**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, a browser's push notifications go through its maker's push service, which the harness cannot reach
- **tusky-android**:
  - Create a poll: gap, PieFed takes the post but not its poll: its Mastodon API (POST /api/v1/statuses) reads no poll
  - Add a keyword filter: gap, PieFed takes no new filter through the Mastodon API (POST /api/v1/filters and /api/v2/filters answer 405): its keyword filters are set on the website and applied to the listings themselves
  - Report a post: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
  - Send a direct message: gap, PieFed refuses a direct status ("direct messages are not statuses here"): its private messages are its chat, which the Mastodon API has no way to reach
  - See a quote post: gap, PieFed's Mastodon statuses carry no quote (Mastodon's quote field): a quoted post shows as a plain post
  - Turn on push notifications: can't test, the app's push notifications go through Google's push service or a UnifiedPush distributor, which the harness's offline emulator cannot reach

## Photos (Pixelfed apps)

### What each app does

| Step | pixeldroid-android | pixelfed-android |
|---|---|---|
| Sign in | yes | yes |
| Open someone's photo | yes | yes |
| See photos from people you follow | yes | yes |
| Post a photo | yes | yes |
| Post several photos at once | untested | untested |
| Post a sensitive photo | yes | yes |
| Like a photo | yes | yes |
| Comment on a photo | yes | yes |
| Bookmark a photo | yes | n/a |
| Share a photo | yes | yes |
| Browse a hashtag | untested | untested |
| Post a photo to followers only | n/a | yes |
| Delete your photo | yes | yes |
| Block a person | untested | untested |
| Report a photo | gap | gap |
| Follow a person | yes | yes |
| See your notifications | yes | yes |
| Send a direct message | untested | yes |
| Read a reply | blocked | yes |
| Send a photo in a message | blocked | yes |
| Watch a story | untested | yes |
| Publish a story | yes | untested |
| Browse trending photos | yes | yes |
| Edit your profile | untested | untested |

### What each app reaches of PieFed

| Feature | pixeldroid-android | pixelfed-android |
|---|---|---|
| Your account | yes | yes |
| Communities | no | no |
| Posts | no | no |
| Comments | yes | yes |
| Votes and likes | yes | yes |
| Boosts | yes | yes |
| Saved posts and bookmarks | yes | no |
| Search | yes | yes |
| Images and galleries | yes* | yes* |
| Editing and deleting | yes | yes |
| Profiles | yes* | yes* |
| Following people | yes | yes |
| Notifications | yes | yes |
| Private messages | untested | yes |
| Blocking and muting | untested | untested |
| Keyword filters | no | no |
| Reports | no | no |
| Polls | no | no |
| Events | no | no |
| Microblogs | yes | yes |
| Followers-only posts | no | yes |
| Content warnings and NSFW | yes | yes |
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
- **pixeldroid-android**:
  - Post a photo to followers only: n/a, PixelDroid's post screen offers no visibility: its posts are public
  - Report a photo: gap, PieFed does not serve the Mastodon API's report (POST /api/v1/reports): report from the website
- **pixelfed-android**:
  - Bookmark a photo: n/a, The Pixelfed app's release (2.0.1) shows no bookmark button on a post: only like, comment and share
  - Report a photo: gap, PieFed does not serve Pixelfed's report (POST /api/v1.1/report answers 404)

## Video (PeerTube apps)

### What each app does

| Step | newpipe-android | p2play-android | peertube-android |
|---|---|---|---|
| Add this site and see its videos | yes | yes | yes |
| Sign in | n/a | yes | yes |
| Play a video | yes | yes | yes |
| Choose a video quality | yes | untested | can't test |
| Search for videos | yes | yes | yes |
| Open a channel | yes | untested | can't test |
| Open an uploader's account | yes | untested | can't test |
| Block an account | n/a | untested | untested |
| Comment on a video | n/a | yes | yes |
| Like a video | n/a | yes | yes |
| Subscribe to a channel | n/a | untested | can't test |
| Unsubscribe from a channel | n/a | blocked | blocked |
| Upload a video | n/a | n/a | yes |
| Edit your video | n/a | n/a | untested |
| Delete your video | n/a | n/a | untested |
| Set a video's language, tags and NSFW flag | n/a | n/a | untested |
| Add a video to a playlist | n/a | untested | can't test |
| See your watch history | n/a | can't test | yes |
| See your notifications | n/a | untested | untested |
| Report a video | n/a | yes | can't test |

### What each app reaches of PieFed

| Feature | newpipe-android | p2play-android | peertube-android |
|---|---|---|---|
| Your account | no | yes | yes |
| Communities | partly | untested | untested |
| Posts | no | no | no |
| Comments | no | yes | yes |
| Votes and likes | no | yes | yes |
| Boosts | no | no | no |
| Saved posts and bookmarks | no | untested | untested |
| Search | yes | yes | yes |
| Images and galleries | no | no | no |
| Editing and deleting | no | no | untested |
| Profiles | yes | untested | untested |
| Following people | no | no | no |
| Notifications | no | untested | untested |
| Private messages | no | no | no |
| Blocking and muting | no | untested | untested |
| Keyword filters | no | no | no |
| Reports | no | yes | untested |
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
  - See your watch history: can't test, P2Play reports a view every ten seconds while a video plays, and the harness's video lasts one second, so it never reports one
- **peertube-android**:
  - Choose a video quality: can't test, The app's player shows no labelled controls to the harness, so its quality setting cannot be reached
  - Open a channel: can't test, In the harness the video page's channel block never finishes loading (the app asks the site nothing for it), so its links to the channel and the uploader cannot be reached
  - Open an uploader's account: can't test, In the harness the video page's channel block never finishes loading (the app asks the site nothing for it), so its links to the channel and the uploader cannot be reached
  - Subscribe to a channel: can't test, The app's search finds videos only, and the harness's channel to subscribe to (Tube more) has none to find it by
  - Add a video to a playlist: can't test, In the harness the app shows Add to playlist greyed out on the video page (with Download and Report), so it cannot be used
  - Report a video: can't test, The harness signs the app in as the video's uploader, and the app greys out Report on your own video

## Podcasts (podcast players)

### What each app does

| Step | antennapod-android | pocketcasts-android | podcastaddict-android |
|---|---|---|---|
| Sign in to sync | yes | can't test | can't test |
| Subscribe to a podcast | yes | can't test | can't test |
| See an episode's details | yes | yes | yes |
| Play an episode | yes | blocked | blocked |
| Sync your subscriptions | yes | blocked | blocked |
| Sync what you played | FAILS | blocked | blocked |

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
| Podcasts | partly | yes* | yes* |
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
- **antennapod-android**:
  - Sync what you played: FAILS, In the harness AntennaPod's gpodder sync never sends the episode it played: no episode actions reach the site (its sync runs and finds the subscriptions); the cause is not found yet
- **pocketcasts-android**:
  - Sign in to sync: can't test, Pocket Casts fetches feeds on its own servers, which cannot reach the harness
  - Subscribe to a podcast: can't test, Pocket Casts fetches feeds on its own servers, which cannot reach the harness
- **podcastaddict-android**:
  - Sign in to sync: can't test, Podcast Addict is published on Google Play only, which the harness cannot install from
  - Subscribe to a podcast: can't test, Podcast Addict is published on Google Play only, which the harness cannot install from
