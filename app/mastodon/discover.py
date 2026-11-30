"""Finding people and things from a Mastodon app: the profile directory, follow suggestions, hashtags followed and
featured, and oEmbed for a post's link.

- directory: the web's people page's list (app.reads.users.directory_people): people who chose to be found, all
  servers' or with `local` this one's, `order=new` newest first, else the most active first, as the page orders them.
- suggestions: PieFed suggests nobody (v2's are empty too, app.mastodon.extras); dismissing one leaves nothing
  suggested, which is so already.
- hashtags: PieFed neither follows nor features a hashtag (Mastodon's followed tags are empty here), so following or
  featuring one is refused and undoing either answers the tag as it is, neither. A featured tag (a profile's) has no
  form either.
- oembed: a post's oEmbed as the web's oembed link answers it (app.post.routes.oembed_document), for a URL naming a
  post on this domain, with the web's checks and rate."""
from urllib.parse import urlsplit

from flask import current_app, g, jsonify, request
from sqlalchemy import desc
from werkzeug.exceptions import HTTPException

from app import db, limiter
from app.mastodon import bp
from app.mastodon.extras import find_tag, tag_entity
from app.mastodon.statuses import Page
from app.models import Post, User
from app.oauth_server.protect import require_oauth
from app.post.routes import oembed_document
from app.reads.users import directory_people
from app.storefront import current_instance_id, normalise_host

DIRECTORY_LIMIT, DIRECTORY_MOST = 40, 80
OEMBED_CACHE_AGE = 86400


def _number(name: str, default: int) -> int:
    value = request.args.get(name, '')
    return int(value) if value.isdigit() and len(value) < 10 else default


@bp.route('/api/v1/directory')
@require_oauth('read:accounts', optional=True)
def directory():
    local = request.args.get('local', '').lower() in ('1', 'true')
    people = directory_people(g.oauth_user.id if g.oauth_user else None, current_instance_id() if local else None)
    if request.args.get('order') == 'new':
        people = people.order_by(desc(User.created), desc(User.id))
    else:
        people = people.order_by(desc(User.post_count + User.post_reply_count + User.reputation), desc(User.id))
    found = people.offset(_number('offset', 0)).limit(min(max(_number('limit', DIRECTORY_LIMIT), 1), DIRECTORY_MOST)).all()
    listing = Page(g.oauth_user, [])
    listing.authors.update({person.id: person for person in found})
    return jsonify([listing.account(person) for person in found])


@bp.route('/api/v1/suggestions')
@require_oauth('read', optional=True)
def suggestions():
    return jsonify([])


@bp.route('/api/v1/suggestions/<int:account_id>', methods=['DELETE'])
@require_oauth('read')
def dismiss_suggestion(account_id):
    return jsonify({})


def _tag_or_404(name: str):
    tag = find_tag(name)
    return (tag, None) if tag is not None else (None, (jsonify({'error': 'Record not found'}), 404))


@bp.route('/api/v1/tags/<name>/follow', methods=['POST'])
@bp.route('/api/v1/tags/<name>/feature', methods=['POST'])
@require_oauth('write:follows')
def follow_tag(name):
    tag, missing = _tag_or_404(name)
    if missing:
        return missing
    return jsonify({'error': 'Validation failed: PieFed follows and features no hashtag'}), 422


@bp.route('/api/v1/tags/<name>/unfollow', methods=['POST'])
@bp.route('/api/v1/tags/<name>/unfeature', methods=['POST'])
@require_oauth('write:follows')
def unfollow_tag(name):
    tag, missing = _tag_or_404(name)
    return missing or jsonify(tag_entity(tag))


@bp.route('/api/v1/featured_tags', methods=['POST'])
@require_oauth('write:accounts')
def feature_tag():
    return jsonify({'error': 'Validation failed: PieFed features no hashtag on a profile'}), 422


@bp.route('/api/v1/featured_tags/<featured_id>', methods=['DELETE'])
@require_oauth('write:accounts')
def unfeature_tag(featured_id):
    return jsonify({'error': 'Record not found'}), 404


def _post_of(url: str) -> Post | None:
    """The post a URL on this domain names (its page, by any of the routes that take its id), or None."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme not in ('http', 'https') or normalise_host(parts.netloc or '') != normalise_host(request.host):
        return None
    try:
        _endpoint, args = current_app.url_map.bind(request.host).match(parts.path or '/', method='GET')
    except HTTPException:   # no page, or a redirect to one: names no post
        return None
    post_id = args.get('post_id')
    return db.session.get(Post, post_id) if isinstance(post_id, int) and 0 < post_id < 2 ** 31 else None


@bp.route('/api/oembed')
@require_oauth('read', optional=True)
def oembed():
    with limiter.limit('10/minute'):
        post = _post_of(request.args.get('url', ''))
        if post is None:
            return jsonify({'error': 'Record not found'}), 404
        try:
            document = oembed_document(post)
        except HTTPException:   # the web's checks: a post the reader may not see is not described, nor said to be there
            return jsonify({'error': 'Record not found'}), 404
        return jsonify({**document, 'author_url': post.author.public_url(), 'cache_age': OEMBED_CACHE_AGE})
