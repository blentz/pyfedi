"""Mastodon's notifications (v1; plan W1.2). PieFed's that have a Mastodon form:

- a new post by a person or community the viewer follows, or in a topic or feed they watch: `status`;
- a reply to their post or comment, and a mention of them: `mention`, with the reply or mentioning status;
- a chat message to them: `mention`, with the message as a direct status (app.mastodon.chats);
- a new follower: `follow`; a follow request: `follow_request`.

Bans, moderation, reports and the rest have none and are not listed. A notification about something the
viewer may no longer read, or that is hidden here, is left out, as the alpha API leaves it out. Pages are cut by
notification id (`max_id`, `since_id`, `min_id`) and named in a Link header. PieFed reports no `api_versions`, so apps
ask for these, not v2's grouped notifications (plan W1.0 inventory)."""
from flask import g, jsonify, request

from app import db
from app.constants import NOTIF_FOLLOW, NOTIF_FOLLOW_REQUEST, NOTIF_MENTION, NOTIF_MESSAGE
from app.hidden_routes import hidden_notifications
from app.mastodon import bp
from app.mastodon.chats import chat_status, find_chat, readable_chat
from app.mastodon.entities import timestamp
from app.mastodon.kinds import COMMENT_TYPES, POST_TYPES, TYPES
from app.mastodon.paging import DEFAULT_LIMIT, MAX_LIMIT, links
from app.mastodon.statuses import Page
from app.mastodon.timelines import readable
from app.models import ChatMessage, Notification, Post, PostReply, User
from app.oauth_server.protect import require_oauth
from app.shared import user as shared_user

_PG_INT_MAX = 2 ** 31 - 1


def _int(name: str) -> int | None:
    value = request.args.get(name, '')
    return int(value) if value.isdigit() and 0 < int(value) <= _PG_INT_MAX else None


def _limit() -> int:
    value = request.args.get('limit', '')
    return min(max(int(value), 1), MAX_LIMIT) if value.isdigit() else DEFAULT_LIMIT


def _kinds() -> list[int]:
    """The PieFed types the request's `types[]` and `exclude_types[]` leave."""
    wanted = set(request.args.getlist('types[]') or request.args.getlist('types')) or set(TYPES.values())
    unwanted = set(request.args.getlist('exclude_types[]') or request.args.getlist('exclude_types'))
    return [kind for kind, name in TYPES.items() if name in wanted and name not in unwanted]


def _subject(notification: Notification):
    """The post or comment a notification is about, or None (a follow has none)."""
    targets = notification.targets or {}
    if notification.notif_type == NOTIF_MESSAGE:
        return find_chat(targets.get('message_id'))
    if notification.notif_type in POST_TYPES or (notification.notif_type == NOTIF_MENTION and
                                                  notification.subtype == 'post_mention'):
        return db.session.get(Post, targets.get('post_id') or 0)
    if notification.notif_type in COMMENT_TYPES or notification.notif_type == NOTIF_MENTION:
        return db.session.get(PostReply, targets.get('comment_id') or 0)
    return None


def shown(rows: list[Notification], viewer_id: int) -> list[tuple]:
    """(notification, author, subject) for each one the viewer may be told of, on this request's domain: not hidden
    here, its author there and not muted with their notifications, and what it is about still readable. The one
    gate for the notifications list and Web Push (app.push_delivery), which asks it on each token's own domain."""
    muted = set(shared_user.muted_ids(viewer_id, notifications_only=True))
    told = []
    for notification, hidden in zip(rows, hidden_notifications(rows)):
        author = db.session.get(User, notification.author_id) if notification.author_id else None
        if hidden or author is None or author.deleted or author.id in muted:
            continue
        subject = _subject(notification)
        may_read = readable_chat if notification.notif_type == NOTIF_MESSAGE else readable
        if notification.notif_type not in (NOTIF_FOLLOW, NOTIF_FOLLOW_REQUEST) and not may_read(subject, viewer_id):
            continue
        told.append((notification, author, subject))
    return told


def _entity(notification: Notification, author: User, subject, page: Page) -> dict:
    entity = {'id': str(notification.id), 'type': TYPES[notification.notif_type],
              'created_at': timestamp(notification.created_at), 'group_key': f'ungrouped-{notification.id}',
              'account': page.account(author)}
    if isinstance(subject, ChatMessage):
        entity['status'] = chat_status(subject, page.viewer_id)
    elif subject is not None:
        entity['status'] = page.statuses([subject])[0]
    return entity


@bp.route('/api/v1/notifications')
@require_oauth('read:notifications')
def notifications():
    query = Notification.query.filter(Notification.user_id == g.oauth_user.id, Notification.notif_type.in_(_kinds()))
    if muted := shared_user.muted_ids(g.oauth_user.id, notifications_only=True):   # a mute with its notifications
        query = query.filter(Notification.author_id.not_in(muted))
    if (max_id := _int('max_id')) is not None:
        query = query.filter(Notification.id < max_id)
    if (since_id := _int('since_id')) is not None:
        query = query.filter(Notification.id > since_id)
    ascending = (min_id := _int('min_id')) is not None
    if ascending:
        query = query.filter(Notification.id > min_id)
    order = Notification.id.asc() if ascending else Notification.id.desc()
    rows = query.order_by(order).limit(_limit()).all()
    if ascending:
        rows.reverse()
    told = shown(rows, g.oauth_user.id)
    page = Page(g.oauth_user, [subject for _n, _a, subject in told if isinstance(subject, (Post, PostReply))])
    page.authors.update({author.id: author for _n, author, _s in told})
    response = jsonify([_entity(notification, author, subject, page) for notification, author, subject in told])
    if rows:   # the rows read, not only those shown: a page of hidden ones still leads on
        response.headers['Link'] = links(str(rows[0].id), str(rows[-1].id))
    return response
