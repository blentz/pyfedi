"""Live in Microblog mode's timelines (modern UI spec §4.2, "Live"): new posts arrive at the top of Following, This
server and Federated without a reload.

Nothing here is a second Live. Following is the home page's Subscribed tab Live (main.home_live_posts), This server
and Federated are the microblogs community's (community.live_posts_fragment): their availability rules, fragment
routes, cursor, SSE feed keys and live_feed.js, unchanged. A modern timeline asks those routes with `?timeline=<tab>`
and the modern page header; they then answer with the tab's own entries, the posts they found filtered through the
tab's query (app.reads.timeline.live). Any other request gets the classic fragment it always did."""
from __future__ import annotations

from flask import make_response, request, url_for
from flask_login import current_user

from app import db, ui
from app.community.live import home_live_available, home_live_key, live_available
from app.models import Community
from app.reads import timeline
from app.utils import (community_membership_private, recently_upvoted_post_replies, recently_upvoted_posts,
                       render_template, user_filters_home)

PARAM = 'timeline'
ITEM = 'm-timeline-entry'   # the class of an entry's list item (ui/modern/_components/note.html), live_feed.js's item


def asked(*tabs: str) -> str | None:
    """The tab a modern timeline asks a Live fragment route for, when it is one of the route's `tabs`, else None: a
    modern viewer's modern page (its header, sent by live_feed.js), never a classic page or a classic viewer."""
    tab = request.args.get(PARAM)
    if tab in tabs and request.headers.get(ui.PAGE_HEADER) == ui.MODERN and ui.is_modern():
        return tab
    return None


def fragment(tab: str, post_ids, cursor: int):
    """The Live fragment as `tab`'s entries: those of `post_ids` the tab lists for the viewer, newest first. The cursor
    is the route's, past every post it found, so one the tab leaves out is not asked for again."""
    entries = timeline.live(current_user, tab, post_ids)
    response = make_response(render_template(
        'timeline/_live_entries.html', entries=entries,
        thread_lengths=timeline.thread_lengths([entry.post for entry in entries], current_user.id),
        recently_upvoted=sorted(recently_upvoted_posts(current_user.id)),
        recently_upvoted_replies=sorted(recently_upvoted_post_replies(current_user.id)),
        content_filters=user_filters_home(current_user.id)))
    response.headers['X-Live-Cursor'] = str(cursor)
    return response


def page_context(tab: str, first_page: bool, entries) -> dict:
    """What a timeline page needs for Live: `live_button` when the tab's first page may be live (classic's rule for the
    page it maps to), and `live` when this page is, asked with `?live=1`; then the list's fragment URL, cursor (the
    newest post on the page) and SSE feed key."""
    if tab == 'following':   # the home page's Subscribed tab
        def available(first):
            return home_live_available(current_user, 'subscribed', 0 if first else 1, '')
        posts_url = url_for('main.home_live_posts', view_filter='subscribed', timeline=tab)
        key = home_live_key('subscribed')
    else:                    # the microblogs community, which refuses a private one's outsiders (visible_community_or_abort)
        community_id = timeline._microblogs_id()
        community = db.session.get(Community, community_id) if community_id is not None else None

        def available(first):
            return community is not None and live_available(community, current_user, 'posts', 1 if first else 2) and \
                not (community.private and community.id not in community_membership_private(current_user.get_id()))
        posts_url = url_for('community.live_posts_fragment', actor=community.link(), timeline=tab) \
            if community is not None else ''
        key = f'community:{community_id}'
    live = request.args.get('live') == '1' and available(first_page)
    return dict(live_button=available(True), live=live, live_item=ITEM, live_posts_url=posts_url, live_key=key,
                live_cursor=max((entry.post.id for entry in entries), default=0) if live else 0)
