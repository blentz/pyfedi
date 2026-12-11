# Favourite emoji and emoji search

Status: implemented 2026-12-10.

## Problem

The reaction picker listed every custom emoji the site knows (ours, then trusted instances', then everyone's) in one
"custom" tab, loaded whole each time it opened. Since custom emoji are learned from microblog servers
(2026-12-10-mastodon-custom-emoji) that list grows with use, and a member had no way to keep the few they use at hand.

## Design

### Favourites

- A member keeps up to `FAVOURITE_EMOJI_MAX` (20) favourite custom emoji, in their own order: table
  `user_favourite_emoji` (`user_id`, `emoji_id`, `position`), both foreign keys `ON DELETE CASCADE` (a removed emoji
  leaves the list; a deleted account takes its list). Unique per user and emoji. Migration `51a3708a9c99`.
- They are any rows of the emoji cache (`Emoji`): ours, or another server's, as the admin's emoji filter leaves them.
  An emoji the filter now excludes is kept but not shown.
- Settings page **Favourite emoji** (`/user/settings/emoji`, in both settings navs): the list with Move up, Move down
  and Remove; the count ("3 of 20"); the search box below. Each change is a POST (`action` = `add`, `remove`, `up`,
  `down`, with `emoji_id`), answered by a redirect back that keeps the search (`q`). Adding past 20, adding twice, or
  naming an emoji that does not exist (or is filtered) changes nothing and says why.

### Search

`search_emoji(query, limit)` over the whole cache, the same for the picker and the settings page:

- The query is lowercased, colons dropped, cut to 48 characters, and split into terms on spaces, `_` and `-`. Every
  term must appear in the token, the aliases or the category (`LIKE`, wildcards escaped). Rows without a URL, and those
  the emoji filter excludes, are left out.
- Ranked by how the first term matches the token: the whole token; its start; the start of one of its words (after
  `_`, `-` or `+`); anywhere in it; then a match only in the aliases or the category. Ties: ours first, then trusted
  instances', then others'; then the shorter token; then the token. The same token with the same image counts once.
- At most `EMOJI_SEARCH_LIMIT` (48) results.

### Picker

- Classic: the categories bar starts with Favourites (shown first when the member has any; else Popular, as before),
  then the standard Unicode categories. The "custom" tab of every emoji is gone; a search box above the bar searches
  the cache as the member types (`/emoji/search?q=…`, 250 ms after the last key) and shows the results in place of
  the category grid; clearing it brings the grid back. Picks go through one delegated click handler.
- Modern: the picker shows the same search box (htmx, the same endpoint, which answers the modern fragment for a
  modern page's request), the member's favourites (loaded when the picker first opens, as the custom emoji were) and
  the popular Unicode set. Each emoji is a submit button of the picker's form. The box belongs to no form (`form=`
  names none), so Enter never sends an empty reaction. With scripts off the picker shows the popular set, as before;
  the settings page, search included, works without scripts.
- `GET /emoji/search` needs a signed-in, verified, approved member (as the picker), and is limited to 120 a minute
  per member.

### Reactions with another server's emoji

A local member who reacts with another server's emoji (one picked from search or favourites) stores only its token.
`reaction_rows` draws it with the reactor's instance's image, then ours, then, new here and only for a member of a
hosted domain, any instance's the admin's emoji filter allows (the lowest id): before, such a reaction showed as text
(a regression of the custom emoji change, whose fallback stopped at ours). A remote reactor never gets a third
server's image for its token (security review): a server could otherwise register a shortcode to put its own image
on other people's reactions. The filter is read in `app/models.py` straight from `Settings` (app.utils imports
models); a stored filter that is not text filters nothing, there and in app.utils, rather than raising.

## Limits

- Favourites are custom emoji only; Unicode emoji are in the standard set.
- A reaction stores the token, not the emoji row, so a token several servers draw differently is shown with the
  reactor's, ours, or the first server's image (as above), not necessarily the one picked.
