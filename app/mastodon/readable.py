"""Whether a viewer may open a post or comment through the Mastodon-style APIs: on its own, below every module that
asks (timelines, statuses, polls, chats, the PeerTube and gpodder APIs), so none of them import one another for it."""
from app import db
from app.constants import POST_STATUS_PUBLISHED
from app.local_only import hidden_here
from app.models import Community, Post, User
from app.permissions import user_access
from app.reads import post as reads_post
from app.reads.viewer import Restrictions
from app.visibility import can_view


def _unpublished_refused(post: Post, viewer_id: int | None) -> bool:
    """Whether a post not yet published (scheduled, a draft, or held for review) is refused the viewer, as its web
    page refuses it (app.post.util.post_refusal, app.post.routes.refuse_unpublished_post): it is its author's, its
    community's moderators' and staff's who moderate every community, and nobody else's until it is published."""
    if post.status >= POST_STATUS_PUBLISHED:
        return False
    if viewer_id is None:
        return True
    if viewer_id == post.user_id:
        return False
    community = db.session.get(Community, post.community_id)
    return not (community.is_moderator(db.session.get(User, viewer_id)) or
                user_access('moderate all communities', viewer_id, on=community))


def readable(row, viewer_id: int | None) -> bool:
    """Whether the viewer may open this post or comment: not deleted, not hidden here, published (or theirs to see
    unpublished, as the web shows it), visible to them, and not in a private community they do not belong to (the read
    layer's refusals; refused and absent are one answer)."""
    if row is None or row.deleted or hidden_here(row, viewer_id is not None):
        return False
    try:
        if isinstance(row, Post):
            if _unpublished_refused(row, viewer_id):
                return False
            reads_post.refuse_unreadable_post(row, viewer_id, Restrictions(viewer_id))
        else:
            if not can_view(row, viewer_id):
                return False
            reads_post.refuse_private_thread(db.session.get(Community, row.community_id), viewer_id)
            return readable(row.post, viewer_id)
    except Exception:
        return False
    return True
