"""People, as a Mastodon app asks for them beyond one account (the app behavior matrix's unserved calls): accounts by
id, account search, an account's followers and following, and familiar followers; and what PieFed keeps none of
(featured tags, identity proofs), answered empty rather than 404, which apps show as an error (the Mastodon app's
profile, when its featured tags fail).

Followers are shown as the person's own profile setting says (app.profile_privacy: a list, a count or nothing; only a
list names anyone), and familiar followers, who are some of them, the same. Whom a person follows has no setting, and
PieFed's own ActivityPub collection answers only its count, so it is listed to the person (and their staff) alone."""
from urllib.parse import urlencode

from flask import g, jsonify, request
from sqlalchemy.exc import NoResultFound

from app import db
from app import profile_privacy
from app.mastodon import bp
from app.mastodon.entities import account
from app.mastodon.paging import DEFAULT_LIMIT, MAX_LIMIT
from app.mastodon.search import _accounts
from app.mastodon.statuses import Page
from app.models import User, UserFollower
from app.oauth_server.protect import require_oauth
from app.reads import users as reads_users

_PG_INT_MAX = 2 ** 31 - 1
MAX_IDS = 40   # accounts asked for by id at once (Mastodon's own limit)


def _viewer_id():
    return g.oauth_user.id if g.oauth_user else None


def _person(account_id: int) -> User | None:
    if account_id > _PG_INT_MAX:
        return None
    try:
        return reads_users.person_by_id(account_id, g.oauth_user is not None, reads_users.BY_NAME)
    except NoResultFound:
        return None


def _ids(name: str) -> list[int]:
    values = request.args.getlist(f'{name}[]') or request.args.getlist(name)
    return [int(value) for value in values[:MAX_IDS] if value.isdigit() and int(value) <= _PG_INT_MAX]


def _not_found():
    return jsonify({'error': 'Record not found'}), 404


def _limit() -> int:
    value = request.args.get('limit', '')
    return min(max(int(value), 1), MAX_LIMIT * 2) if value.isdigit() else DEFAULT_LIMIT * 2   # Mastodon: 40, 80


@bp.route('/api/v1/accounts')
@require_oauth('read:accounts', optional=True)
def accounts_by_id():
    found = []
    for account_id in _ids('id'):
        person = _person(account_id)
        if person is not None:
            found.append(account(person, _viewer_id()))
    return jsonify(found)


@bp.route('/api/v1/accounts/search')
@require_oauth('read:accounts')
def search_accounts():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    offset = request.args.get('offset', '')
    return jsonify(_accounts(q, g.oauth_user.id, _limit() // 2, int(offset) if offset.isdigit() else 0,
                             Page(g.oauth_user, [])))


def _follow_page(person: User, rows_query, who):
    """A page of `rows_query` (UserFollower rows, newest first, `max_id` a row's id), each answered as `who(row)`,
    with Mastodon's Link to the next page."""
    limit = _limit()
    max_id = request.args.get('max_id', '')
    if max_id.isdigit():
        rows_query = rows_query.filter(UserFollower.id < int(max_id))
    rows = rows_query.order_by(UserFollower.id.desc()).limit(limit).all()
    people = [account(person_row, _viewer_id()) for person_row in
              (db.session.get(User, who(row)) for row in rows) if person_row is not None and not person_row.deleted]
    response = jsonify(people)
    if len(rows) == limit:
        query = urlencode({'max_id': rows[-1].id, 'limit': limit})
        response.headers['Link'] = f'<{request.base_url}?{query}>; rel="next"'
    return response


def _accepted():
    return UserFollower.query.filter(UserFollower.is_inward.is_(False), UserFollower.is_accepted.is_(True))


@bp.route('/api/v1/accounts/<int:account_id>/followers')
@require_oauth('read:accounts', optional=True)
def account_followers(account_id):
    person = _person(account_id)
    if person is None:
        return _not_found()
    if profile_privacy.followers_shown(person, _viewer_id()) != profile_privacy.FOLLOWERS_LIST:
        return jsonify([])
    return _follow_page(person, _accepted().filter(UserFollower.remote_user_id == person.id),
                        lambda row: row.local_user_id)


@bp.route('/api/v1/accounts/<int:account_id>/following')
@require_oauth('read:accounts', optional=True)
def account_following(account_id):
    person = _person(account_id)
    if person is None:
        return _not_found()
    if not profile_privacy.exempt(person, _viewer_id()) or not person.is_local():
        return jsonify([])
    return _follow_page(person, _accepted().filter(UserFollower.local_user_id == person.id),
                        lambda row: row.remote_user_id)


@bp.route('/api/v1/accounts/familiar_followers')
@require_oauth('read:follows')
def familiar_followers():
    """For each account asked for, the people the viewer follows who follow it, where its followers are shown."""
    mine = db.session.query(UserFollower.remote_user_id).filter(
        UserFollower.local_user_id == g.oauth_user.id, UserFollower.is_inward.is_(False),
        UserFollower.is_accepted.is_(True))
    answer = []
    for account_id in _ids('id'):
        person = _person(account_id)
        if person is None:
            continue
        people = []
        if profile_privacy.followers_shown(person, g.oauth_user.id) == profile_privacy.FOLLOWERS_LIST:
            theirs = db.session.query(UserFollower.local_user_id).filter(
                UserFollower.remote_user_id == person.id, UserFollower.is_inward.is_(False),
                UserFollower.is_accepted.is_(True))
            people = User.query.filter(User.id.in_(mine), User.id.in_(theirs), User.deleted.is_(False)). \
                order_by(User.id).limit(MAX_LIMIT).all()
        answer.append({'id': str(person.id), 'accounts': [account(friend, g.oauth_user.id) for friend in people]})
    return jsonify(answer)


@bp.route('/api/v1/featured_tags')
@bp.route('/api/v1/featured_tags/suggestions')
@require_oauth('read:accounts')
def featured_tags():
    """PieFed features no hashtags on a profile."""
    return jsonify([])


@bp.route('/api/v1/accounts/<int:account_id>/featured_tags')
@bp.route('/api/v1/accounts/<int:account_id>/identity_proofs')
@require_oauth('read:accounts', optional=True)
def accounts_empty(account_id):
    """None kept: featured hashtags, and identity proofs (Keybase's, which Mastodon itself retired)."""
    return jsonify([]) if _person(account_id) is not None else _not_found()
