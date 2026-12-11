"""Custom emoji carried by ActivityPub objects (spec 2026-12-10-mastodon-custom-emoji).

Mastodon, Misskey, Akkoma, Pleroma, GoToSocial and PieFed put an `Emoji` entry in the `tag` of each object (Note,
ChatMessage, EmojiReact, actor) whose text uses a custom emoji. They are learned here under the author's instance, and
remote content is drawn with its own instance's emoji only."""
import re

from sqlalchemy import func

from app import db
from app.models import Emoji, Instance
from app.storefront import hosted_instance_ids
from app.utils import emoji_url_filtered, forget_emoji, instance_emoji, get_setting, instance_allowed, \
    instance_banned

EMOJI_TAGS_MAX = 64                                  # the most Emoji tags read from one object
EMOJI_PER_INSTANCE_MAX = 2000                        # the most emoji learned from one instance
_SHORTCODE_RE = re.compile(r':?([A-Za-z0-9_+-]{1,48}):?')   # fits Emoji.token, String(50), with its colons
_URL_MAX = 1024                                      # Emoji.url
_URL_BAD_RE = re.compile(r'[\s"\'<>`\\]')


def _icon_url(icon) -> str | None:
    if isinstance(icon, list):
        icon = icon[0] if icon else None
    if isinstance(icon, dict):
        icon = icon.get('url')
        if isinstance(icon, dict):          # Link object
            icon = icon.get('href')
    if not isinstance(icon, str) or len(icon) > _URL_MAX or not icon.lower().startswith('https://') \
            or _URL_BAD_RE.search(icon):
        return None
    return icon


def emoji_tags(obj) -> dict:
    """The Emoji tags of `obj`: {lowercased ':token:': (':token:' as sent, image url)}."""
    tags = obj.get('tag') if isinstance(obj, dict) else None
    if isinstance(tags, dict):
        tags = [tags]
    if not isinstance(tags, list):
        return {}
    found = {}
    for tag in tags[:EMOJI_TAGS_MAX]:
        if not isinstance(tag, dict) or tag.get('type') != 'Emoji' or not isinstance(tag.get('name'), str):
            continue
        shortcode = _SHORTCODE_RE.fullmatch(tag['name'].strip())
        url = _icon_url(tag.get('icon'))
        if shortcode and url:
            token = f':{shortcode.group(1)}:'
            found.setdefault(token.lower(), (token, url))
    return found


def _learns_for(instance_id, session) -> bool:
    if not instance_id or instance_id in hosted_instance_ids():   # ours are the admin's list (row 1)
        return False
    instance = session.get(Instance, instance_id)
    if instance is None or not instance.domain:
        return False
    if get_setting('use_allowlist', False):
        return instance_allowed(instance.domain)
    return not instance_banned(instance.domain)


def learn_emoji(obj, instance_id, session=None) -> dict:
    """Store `obj`'s Emoji tags under `instance_id` (not committed: the caller's commit stores them with the content
    that used them). The ones stored or already known, {lowercased token: url}; empty when that instance's emoji are
    not learned (ours, banned, not allowlisted) or the admin's filter excludes them. `session`: the caller's, when
    it is not db.session."""
    session = session or db.session
    tags = emoji_tags(obj)
    if not tags or not _learns_for(instance_id, session):
        return {}
    learned, changed = {}, False
    room = EMOJI_PER_INSTANCE_MAX - session.query(func.count(Emoji.id)).filter(Emoji.instance_id == instance_id).scalar()
    existing = {e.token.lower(): e for e in
                session.query(Emoji).filter(Emoji.instance_id == instance_id,
                                            func.lower(Emoji.token).in_(list(tags))).order_by(Emoji.id).all()}
    for key, (token, url) in tags.items():
        if emoji_url_filtered(url):
            continue
        row = existing.get(key)
        if row is None:
            if room <= 0:   # full: what it already has still draws, nothing new is stored or drawn
                continue
            session.add(Emoji(instance_id=instance_id, token=token, url=url))
            room -= 1
            changed = True
        elif row.url != url:
            row.url = url
            changed = True
        learned[key] = url
    if changed:
        forget_emoji()
    return learned


def remote_emoji(obj, instance_id, session=None) -> dict:
    """What remote content (`obj`, from `instance_id`) is drawn with: its instance's known emoji, overridden by its own
    tags (which are learned). Never another instance's, never ours: an author without such an emoji gets the text."""
    if not _learns_for(instance_id, session or db.session):
        return {}
    known = dict(instance_emoji(instance_id))
    known.update(learn_emoji(obj, instance_id, session))
    return known


def learn_relayed_reaction_emoji(reaction, user, emoji, session=None) -> dict:
    """A custom-emoji reaction relayed in an Announce (a community passing its members' votes on): the relay's copy
    teaches nothing, so when the reactor's instance has no image for `emoji` yet, the reaction is fetched from the
    reactor's own server and its tags are learned from that copy (learn_emoji). Fetched only when its id is on the
    reactor's host, and learned only when the fetched object is that reaction: the same id, a Like or EmojiReact by
    `user` with `emoji` as its content. What learn_emoji returns, or {} when nothing was fetched or it did not match.
    An emoji the instance already has is never fetched again, so each one costs at most one fetch until it is known."""
    from app.activitypub.util import _id_of, fetch_object_capped, host_of   # cycle: util imports this module
    session = session or db.session
    if not isinstance(emoji, str) or not _SHORTCODE_RE.fullmatch(emoji) or not emoji.startswith(':') \
            or not _learns_for(user.instance_id, session):
        return {}
    known = session.query(Emoji.id).filter(Emoji.instance_id == user.instance_id,
                                           func.lower(Emoji.token) == emoji.lower()).first()
    if known is not None:
        return {}
    reaction_id = _id_of(reaction)
    actor_id = (user.ap_profile_id or '').lower()
    reactor_host = host_of(actor_id)
    if not reaction_id or not reactor_host or host_of(reaction_id) != reactor_host:
        return {}
    fetched, _ = fetch_object_capped(reaction_id)   # inbox processing: one attempt, no sleep (D775)
    if fetched is None or fetched.get('id') != reaction_id or fetched.get('type') not in ('Like', 'EmojiReact') \
            or _id_of(fetched.get('actor')).lower() != actor_id or fetched.get('content') != emoji:
        return {}
    return learn_emoji(fetched, user.instance_id, session)
