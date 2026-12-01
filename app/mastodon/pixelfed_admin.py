"""Pixelfed's admin API (`/api/admin/*`, which the admin screens of Pixelfed's app call), mapped onto what PieFed's
admin pages do, as Mastodon's (app.mastodon.admin) and PeerTube's (app.peertube.admin) are (owner instruction
2026-11-30; spec 2026-11-30-peertube-pixelfed-completion §11.4).

A token reaches it only with the admin scopes, which are granted to a person holding the role an admin maps them to,
and reach no further than that role's permissions the person holds (app.oauth_server.admin_scopes). Pixelfed answers
anyone else 404, as it answers a person who is no admin or a token without `admin:read` or `admin:write`. Each route
then asks the permission its web page asks, on the row acted on, and writes through that page's code
(app.shared.admin, app.shared.report):

- mod-reports: the admin reports queue ('administer all users'); its ignore is the queue's;
- users: the admin users page's local accounts ('administer all users'); a deletion is the users page's;
- profiles: every account the users page lists, remote ones too ('administer all users');
- instances: the instances page ('change instance settings'); a ban is the federation page's blocklist;
- stats: the counts of those pages, each as the person may see it, and the posts NodeInfo publishes.

What PieFed keeps none of is answered as a Pixelfed with none answers: no autospam is ever flagged, so its list is
empty and no entry is found; the configuration screen is Pixelfed's config cache, answered 400 as a Pixelfed with it
off. Moderation PieFed has no form of (an account or instance unlisted, put behind a content warning or stripped of
links, an address marked checked, counts recounted) is refused (422), never answered as done. The rest of
`/api/admin/*` stays refused in app.mastodon.pixelfed_more. Ids come in the query string and the body, never the path,
so each is looked up through what the page lists, and one hidden here, out of reach or held by nobody answers alike.

Shapes are Pixelfed's server's (v0.15.2): AdminApiController, AdminUser, AdminInstance."""
from datetime import timedelta
from urllib.parse import urlencode

from flask import g, jsonify, request
from sqlalchemy import asc, desc, false

from app import db
from app.activitypub.util import local_posts
from app.admin.routes import delete_user_account
from app.constants import REPORT_TYPE_POST, REPORT_TYPE_REPLY, REPORT_TYPE_USER
from app.mastodon import bp
from app.mastodon.entities import account, timestamp
from app.mastodon.pixelfed import REPORT_TYPES
from app.mastodon.readable import readable
from app.mastodon.statuses import Page
from app.models import BannedInstances, Instance, Post, PostReply, Report, User, UserTotpSecret, utcnow
from app.oauth_server.admin_scopes import admin_permissions
from app.oauth_server.protect import require_oauth
from app.permissions import user_access
from app.shared import admin as shared_admin
from app.shared.report import admin_refusal, ignore_report
from app.storefront import current_storefront, domain_base_url, domain_for_host, hidden_instance_ids

REPORTS_PAGE, USERS_PAGE, INSTANCES_PAGE, PROFILES_PAGE = 6, 10, 10, 20   # Pixelfed's
MOST_PAGES = 10_000   # a page number past this lists nothing anyone could page to
PIXELFED_KINDS = (REPORT_TYPE_USER, REPORT_TYPE_POST, REPORT_TYPE_REPLY)   # a profile's or a status's
STATUS_CLASS, PROFILE_CLASS = 'App\\Status', 'App\\Profile'
REPORT_ACTIONS = ('ignore', 'cw', 'unlist')
USER_ACTIONS = ('unlisted', 'cw', 'no_autolink', 'refresh_stats', 'verify_email', 'delete')
AUTOSPAM_ACTIONS = ('dismiss', 'approve', 'dismiss-all', 'approve-all', 'delete-post', 'delete-account')
INSTANCE_KEYS = ('unlisted', 'auto_cw', 'banned')
INSTANCE_FILTERS = ('all', 'unlisted', 'auto_cw', 'banned')
INSTANCE_SORTS = ('id', 'status_count', 'user_count', 'domain')
PROFILE_SORTS = ('id', 'followers_count', 'status_count')
NO_FORM = {
    'cw': 'PieFed does not put a post behind a content warning for a report: remove it instead',
    'unlist': 'PieFed does not unlist a post: remove it instead',
    'unlisted': 'PieFed does not unlist an account: ban it instead',
    'no_autolink': 'PieFed does not strip the links of an account',
    'refresh_stats': "PieFed keeps an account's counts as they change, with nothing to recount",
    'verify_email': 'PieFed does not mark an address checked for its owner',
    'auto_cw': "PieFed does not put an instance's posts behind a content warning",
}
UNLISTED_INSTANCE = 'PieFed does not unlist an instance: block it instead'
AT_ADMINS = 'Cannot moderate admin accounts'


def _refused(reason: str, status: int = 422):
    return jsonify({'error': reason}), status


def _not_found():
    return _refused('Record not found', 404)


def _held(writing: bool = False) -> set[str]:
    """The permissions the token may use: the admin scopes' role's that the person holds (none without the scopes)."""
    return admin_permissions(g.oauth_token.scope, g.oauth_user, writing)


def _fields() -> dict:
    """The request's fields: a JSON body or a form, over the query string, as Laravel's `input` reads them."""
    fields = {**request.args.to_dict(), **request.form.to_dict()}
    body = request.get_json(silent=True)
    if isinstance(body, dict):
        fields.update(body)
    return fields


def _truthy(value) -> bool | None:
    """PHP's FILTER_VALIDATE_BOOLEAN of `value`, None for a value that is neither."""
    text = str(value).strip().lower()
    return True if text in ('1', 'true', 'on', 'yes') else False if text in ('0', 'false', 'off', 'no') else None


def _page_number() -> int | None:
    """Laravel's `page`, from 1; None for one past any page there could be."""
    raw = request.args.get('page', '1')
    number = int(raw) if raw.isdigit() and len(raw) <= 9 else 1
    return max(number, 1) if number <= MOST_PAGES else None


def _cursor_page(query, column, order, per_page: int, path: str, entity, position=int):
    """Laravel's cursor page of `query` by `column` (unique) in `order` (asc or desc): `cursor` is the position the
    page starts after, never a row looked up; a cursor that is no position is refused, as Laravel refuses one it
    cannot decode. Answered as a resource collection: `data`, `links` and `meta`."""
    raw = request.args.get('cursor', '')
    if raw:
        try:
            after = position(raw) if len(raw) <= 256 else None
        except ValueError:
            after = None
        if after is None:
            return _refused('cursor is not a position', 400)
        query = query.filter(column > after if order is asc else column < after)
    rows = query.order_by(order(column)).limit(per_page + 1).all()
    shown, more = rows[:per_page], len(rows) > per_page
    following = str(getattr(shown[-1], column.key)) if more else None
    base = domain_base_url(current_storefront()) + path
    kept = [(name, value) for name, value in request.args.items(multi=True) if name != 'cursor']
    return jsonify({'data': [entity(row) for row in shown],
                    'links': {'first': None, 'last': None, 'prev': None,
                              'next': f'{base}?{urlencode(kept + [("cursor", following)])}' if following else None},
                    'meta': {'path': base, 'per_page': per_page, 'next_cursor': following, 'prev_cursor': None}})


def _whole(raw: str) -> int:
    if not raw.isdigit() or len(raw) > 10:
        raise ValueError(raw)
    return int(raw)


# Who reaches it -------------------------------------------------------------------------------------------------------

@bp.route('/api/admin/supported')
@require_oauth('read')
def pixelfed_admin_supported():
    """Whether the token reaches administration at all."""
    return jsonify({'supported': True}) if _held() else _not_found()


# Reports: the admin reports queue ('administer all users') ------------------------------------------------------------

def _queue(status: str = 'open'):
    """The queue's reports the person may see in `status`, of a profile or a status (a community's or a
    conversation's has no Pixelfed form), or None when they administer users nowhere."""
    if 'administer all users' not in _held():
        return None
    reports = shared_admin.reports(g.oauth_user, status)
    return reports.filter(Report.type.in_(PIXELFED_KINDS)) if reports is not None else None


def _kind_of(report: Report) -> str:
    """Pixelfed's report type, from the reasons its report wrote (app.mastodon.pixelfed.REPORT_TYPES), else other."""
    return next((kind for kind, reasons in REPORT_TYPES.items() if reasons == report.reasons), 'other')


def _status(row, viewer: User) -> dict:
    return Page(viewer, [row]).statuses([row])[0]


def mod_report(report: Report) -> dict | None:
    """Pixelfed's mod report, or None for one with nothing its form can show (what it is about gone, or unreadable to
    the person): the account that filed it unless that is hidden here (`shown_reporter`), and the status or the
    profile it is about, the user id beside a local one."""
    viewer = g.oauth_user
    entry = {'id': report.id, 'type': _kind_of(report), 'message': report.description or '',
             'created_at': timestamp(report.created_at)}
    if (reporter := shared_admin.shown_reporter(report)) is not None:
        entry['reported_by_account'] = account(reporter, viewer.id)
    if report.type == REPORT_TYPE_USER:
        person = db.session.get(User, report.suspect_user_id) if report.suspect_user_id else None
        if person is None or person.deleted:
            return None
        entry.update({'object_id': str(person.id), 'object_type': PROFILE_CLASS,
                      'account': account(person, viewer.id)})
        if person.is_local():
            entry['account']['user_id'] = str(person.id)
        return entry
    model, row_id = (PostReply, report.suspect_post_reply_id) if report.type == REPORT_TYPE_REPLY else \
        (Post, report.suspect_post_id)
    row = db.session.get(model, row_id) if row_id else None
    if row is None or not readable(row, viewer.id):
        return None
    entry.update({'object_type': STATUS_CLASS, 'status': _status(row, viewer)})
    entry['object_id'] = entry['status']['id']
    if row.author.is_local():
        entry['status']['user_id'] = str(row.author.id)
    parent = None
    if isinstance(row, PostReply):
        parent = db.session.get(PostReply, row.parent_id) if row.parent_id else db.session.get(Post, row.post_id)
    if parent is not None and readable(parent, viewer.id):
        entry['parent'] = _status(parent, viewer)
    return entry


@bp.route('/api/admin/mod-reports/list')
@require_oauth('read')
def pixelfed_mod_reports():
    """The queue's open reports, newest first, six a page by `page`, as Pixelfed's; one with nothing to show is left
    out of its page, as Pixelfed leaves it out."""
    queue, page = _queue(), _page_number()
    if queue is None:
        return _not_found()
    if page is None:
        return jsonify([])
    rows = queue.order_by(desc(Report.created_at), desc(Report.id)).offset((page - 1) * REPORTS_PAGE) \
        .limit(REPORTS_PAGE).all()
    return jsonify([shown for shown in (mod_report(row) for row in rows) if shown is not None])


@bp.route('/api/admin/mod-reports/handle', methods=['POST'])
@require_oauth('write')
def pixelfed_mod_report_handle():
    """The queue's ignore (app.shared.report.ignore_report) of an open report the person sees. Pixelfed's content
    warning and unlisting have no PieFed form, and any other action is one Pixelfed refuses (403)."""
    if 'administer all users' not in _held(writing=True):
        return _not_found()
    fields = _fields()
    action, raw = fields.get('action'), fields.get('id')
    if not isinstance(action, str) or not action or raw in (None, ''):
        return _refused('The action and id fields are required.')
    if action not in REPORT_ACTIONS:
        return _refused('This action is not allowed', 403)
    report = shared_admin.report_of(g.oauth_user, _whole_or_none(raw), 'open')
    if report is None or report.type not in PIXELFED_KINDS:
        return _not_found()
    if action != 'ignore':
        return _refused(NO_FORM[action])
    if admin_refusal(g.oauth_user, report) is not None:   # oneself, or an account above them (RB6)
        return _refused('This action is not allowed', 403)
    ignore_report(report, g.oauth_user)
    return jsonify({'success': True})


def _whole_or_none(raw) -> int | None:
    try:
        return _whole(str(raw))
    except ValueError:
        return None


# Autospam: PieFed flags none ------------------------------------------------------------------------------------------

@bp.route('/api/admin/autospam/list')
@require_oauth('read')
def pixelfed_autospam():
    """No post is ever held as autospam here: none to list."""
    return jsonify([]) if 'administer all users' in _held() else _not_found()


@bp.route('/api/admin/autospam/handle', methods=['POST'])
@require_oauth('write')
def pixelfed_autospam_handle():
    """None is held, so whatever is named is none (Pixelfed's findOrFail)."""
    if 'administer all users' not in _held(writing=True):
        return _not_found()
    fields = _fields()
    if fields.get('action') not in AUTOSPAM_ACTIONS or fields.get('id') in (None, ''):
        return _refused('The action and id fields are required.')
    return _not_found()


# Configuration: Pixelfed's config cache, which PieFed has none of ---------------------------------------------------

def _no_config_cache(writing: bool):
    """Pixelfed's configuration screen edits its config cache, which a Pixelfed with it off answers 400; PieFed's
    settings are its admin pages'."""
    if 'change instance settings' not in _held(writing):
        return _not_found()
    return _refused('PieFed is configured on its admin pages', 400)


@bp.route('/api/admin/config')
@require_oauth('read')
def pixelfed_admin_config():
    return _no_config_cache(False)


@bp.route('/api/admin/config/update', methods=['POST'])
@require_oauth('write')
def pixelfed_admin_config_update():
    return _no_config_cache(True)


# Users: the admin users page's local accounts ('administer all users') ---------------------------------------------

def admin_user(person: User) -> dict:
    """Pixelfed's AdminUser. Personal data only as the web's admin pages show it to the person for this account
    (app.shared.admin.shows_email, shows_address): the address, whether it was checked and whether two factors guard
    the account to whoever administers it, the address it signed in from to whoever may see account details;
    otherwise blank. PieFed keeps no time an address was checked, only that it was: the account's creation stands for
    it."""
    actor, held = g.oauth_user, _held()
    administers = shared_admin.shows_email(actor, person, held)
    entity = account(person, actor.id)
    two_factor = administers and db.session.query(UserTotpSecret.id).filter_by(user_id=person.id).first() is not None
    return {
        'id': str(person.id), 'profile_id': str(person.id), 'name': person.title or None,
        'username': person.user_name, 'is_admin': person.is_admin(),
        'email': (person.email or '') if administers else '',
        'email_verified_at': timestamp(person.created) if administers and person.verified else None,
        'two_factor_enabled': two_factor, 'register_source': None,
        'app_register_ip': person.ip_address if shared_admin.shows_address(actor, person, held) else None,
        'has_interstitial': False, 'last_active_at': timestamp(person.last_seen) if person.last_seen else None,
        'created_at': timestamp(person.created), 'avatar': entity['avatar'], 'bio': person.about or '',
        'statuses_count': entity['statuses_count'], 'following_count': entity['following_count'],
        'followers_count': entity['followers_count'], 'is_private': entity['locked'],
    }


UNMODERATED = {'unlisted': False, 'cw': False, 'no_autolink': False}   # PieFed puts no account in these states


def _local_accounts(writing: bool = False):
    if 'administer all users' not in _held(writing):
        return None
    people = shared_admin.accounts(g.oauth_user)
    return people.filter(User.ap_id.is_(None)) if people is not None else None


@bp.route('/api/admin/users/list')
@require_oauth('read')
def pixelfed_admin_users():
    """The users page's local accounts, by `q` (a part of the name) and `sort`, ten a page by `cursor`."""
    people = _local_accounts()
    if people is None:
        return _not_found()
    sort = request.args.get('sort', 'desc')
    if sort not in ('asc', 'desc'):
        return _refused('The selected sort is invalid.')
    if (q := request.args.get('q', '')):
        people = people.filter(User.user_name.ilike(f'%{q}%'))
    return _cursor_page(people, User.id, asc if sort == 'asc' else desc, USERS_PAGE, '/api/admin/users/list',
                        admin_user, _whole)


def _administered(raw, writing: bool = False) -> User | None:
    """The local account `raw` names if the users page lists it to the person, else None: an id that is no id, held
    by nobody, hidden here, remote or out of their reach, alike (app.shared.admin.account_named)."""
    people = _local_accounts(writing)
    person = shared_admin.account_named(raw) if people is not None else None
    return person if person is not None and people.filter(User.id == person.id).first() is not None else None


@bp.route('/api/admin/users/get')
@require_oauth('read')
def pixelfed_admin_user():
    """One account, with what Pixelfed's moderation screen shows beside it: the reports about it the person's queue
    lists. PieFed keeps no count of its messages sent or of other servers' reports to show."""
    person = _administered(request.args.get('user_id'))
    if person is None:
        return _not_found()
    queue = _queue('any')
    reported = queue.filter(shared_admin.about_account(person.id)).count()
    return jsonify({'data': admin_user(person),
                    'meta': {'cached_at': timestamp(utcnow()), 'account': account(person, g.oauth_user.id),
                             'dms_sent': None, 'report_count': reported, 'remote_report_count': None,
                             'moderation': UNMODERATED}})


@bp.route('/api/admin/users/action', methods=['POST'])
@require_oauth('write')
def pixelfed_admin_user_action():
    """`delete` is the users page's delete (never the first account, nor anyone the person may not act on, as the
    page's RB6 rule has it); the rest has no PieFed form."""
    if _local_accounts(writing=True) is None:
        return _not_found()
    fields = _fields()
    action = fields.get('action')
    if action not in USER_ACTIONS or fields.get('id') in (None, ''):
        return _refused('The selected action is invalid.')
    person = _administered(fields.get('id'), writing=True)
    if person is None:
        return _not_found()
    if action != 'delete':
        return _refused(NO_FORM[action])
    if not shared_admin.may_delete_account(g.oauth_user, person):
        return _refused(AT_ADMINS, 400)
    delete_user_account(person, g.oauth_user)
    return jsonify({'status': 200, 'msg': 'deleted'})


# Profiles: every account the users page lists, local and remote ('administer all users') -------------------------

def admin_profile(person: User) -> dict:
    """Pixelfed's AdminProfile: the account, its domain, and the limits on it, of which PieFed has none but a ban."""
    entity = account(person, g.oauth_user.id)
    entity.update({'domain': None if person.is_local() else person.ap_domain, 'status': None,
                   'limits': {'exist': False, 'autocw': False, 'unlisted': False, 'no_autolink': False,
                              'banned': False}})
    return entity


def _profiles(writing: bool = False):
    """The accounts the users page lists the person that Pixelfed lists as profiles (none banned, as none suspended
    there), or None when they administer none."""
    if 'administer all users' not in _held(writing):
        return None
    people = shared_admin.accounts(g.oauth_user)
    return people.filter(User.banned.is_(False)) if people is not None else None


@bp.route('/api/admin/profiles/list')
@require_oauth('read')
def pixelfed_admin_profiles():
    """By `q` (the start of the name), `filter` (local or remote) and `sort`, twenty a page by `cursor`. PieFed
    counts no account's followers or posts to sort by apart from the account, so those sorts come in its order."""
    people = _profiles()
    if people is None:
        return _not_found()
    args = request.args
    sort, sort_by, kind = args.get('sort', 'desc'), args.get('sort_by', 'id'), args.get('filter', 'all')
    if sort not in ('asc', 'desc') or sort_by not in PROFILE_SORTS or kind not in ('all', 'local', 'remote') or \
            len(args.get('q', '')) > 120:
        return _refused('The given data was invalid.')
    if (q := args.get('q', '').strip().lstrip('@')):
        people = people.filter(User.user_name.ilike(f'{q}%'))
    if kind != 'all':
        people = people.filter(User.ap_id.is_(None) if kind == 'local' else User.ap_id.isnot(None))
    return _cursor_page(people, User.id, asc if sort == 'asc' else desc, PROFILES_PAGE, '/api/admin/profiles/list',
                        admin_profile, _whole)


@bp.route('/api/admin/profiles/get')
@require_oauth('read')
def pixelfed_admin_profile():
    """One profile, with the reports about it the person's queue lists."""
    people = _profiles()
    person = shared_admin.account_named(request.args.get('id')) if people is not None else None
    if person is None or people.filter(User.id == person.id).first() is None:
        return _not_found()
    about = shared_admin.about_account(person.id)
    return jsonify({'data': admin_profile(person),
                    'meta': {'report_count': _queue('any').filter(about).count(),
                             'open_report_count': _queue().filter(about).count(), 'autospam_count': 0,
                             'is_admin': person.is_admin()}})


@bp.route('/api/admin/profiles/moderate', methods=['POST'])
@require_oauth('write')
def pixelfed_admin_profile_moderate():
    """Pixelfed's limits on a profile have no PieFed form: refused, never answered as done."""
    if _profiles(writing=True) is None:
        return _not_found()
    fields = _fields()
    key = fields.get('key')
    if key not in ('unlisted', 'cw', 'no_autolink') or fields.get('id') in (None, '') or \
            fields.get('value') in (None, ''):
        return _refused('The given data was invalid.')
    person = shared_admin.account_named(fields.get('id'))
    if person is None or _profiles(writing=True).filter(User.id == person.id).first() is None:
        return _not_found()
    return _refused(NO_FORM[key] if key != 'cw' else 'PieFed does not put an account behind a content warning')


# Instances: the instances page ('change instance settings'); a ban is the federation page's blocklist -------------

def _instances(writing: bool = False):
    """The instance rows the instances page lists, none hidden on this storefront, or None when the person may not
    see the page."""
    if 'change instance settings' not in _held(writing) or not shared_admin.may_change_federation(g.oauth_user):
        return None
    return Instance.query.filter(Instance.id.not_in(hidden_instance_ids()))


def _blocked(domain: str) -> bool:
    return shared_admin.instance_blocks().filter(BannedInstances.domain == domain).first() is not None


def admin_instance(row: Instance) -> dict:
    """Pixelfed's AdminInstance: blocked when the federation page's blocklist names it. PieFed counts no instance's
    accounts or posts, keeps no crawl and blocks no subdomain with a domain; the note is the instance's edit page's,
    shown only to whoever may open it ('manage remote instances')."""
    notes = row.admin_note if 'manage remote instances' in _held() and \
        user_access('manage remote instances', g.oauth_user.id) else None
    return {'id': row.id, 'domain': row.domain, 'software': row.software, 'unlisted': False, 'auto_cw': False,
            'banned': _blocked(row.domain), 'user_count': None, 'status_count': None, 'last_crawled_at': None,
            'notes': notes, 'base_domain': None, 'ban_subdomains': None, 'actors_last_synced_at': None,
            'created_at': timestamp(row.created_at)}


@bp.route('/api/admin/instances/list')
@require_oauth('write')
def pixelfed_admin_instances():
    """The instances page's rows by `q`, `filter`, `sort` and `sort_by`, ten a page by `cursor` (Pixelfed asks
    `admin:write` of this list). PieFed counts no instance's accounts or posts, so sorted by those, every count is
    alike and the rows come in their order."""
    rows = _instances(writing=True)
    if rows is None:
        return _not_found()
    args = request.args
    sort, sort_by, kind = args.get('sort', 'desc'), args.get('sort_by', 'id'), args.get('filter', 'all')
    if sort not in ('asc', 'desc') or sort_by not in INSTANCE_SORTS or kind not in INSTANCE_FILTERS:
        return _refused('The given data was invalid.')
    if (q := args.get('q', '')):
        rows = rows.filter(Instance.domain.ilike(f'%{q}%'))
    if kind == 'banned':
        rows = rows.filter(Instance.domain.in_(shared_admin.instance_blocks().with_entities(BannedInstances.domain)))
    elif kind in ('unlisted', 'auto_cw'):
        rows = rows.filter(false())
    column, position = (Instance.domain, str) if sort_by == 'domain' else (Instance.id, _whole)
    return _cursor_page(rows, column, asc if sort == 'asc' else desc, INSTANCES_PAGE, '/api/admin/instances/list',
                        admin_instance, position)


def _instance(raw, writing: bool = False) -> Instance | None:
    rows = _instances(writing)
    found = _whole_or_none(raw if raw is not None else '')
    return rows.filter(Instance.id == found).first() if rows is not None and found is not None else None


@bp.route('/api/admin/instances/get')
@require_oauth('read')
def pixelfed_admin_instance():
    row = _instance(request.args.get('id'))
    return jsonify(admin_instance(row)) if row is not None else _not_found()


@bp.route('/api/admin/instances/moderate', methods=['POST'])
@require_oauth('write')
def pixelfed_admin_instance_moderate():
    """`banned` puts the instance on the federation page's blocklist, or takes it off, as the page's save does (its
    modlog entry and its cache); a block a subscription made is the subscription's, not the page's to lift. PieFed
    neither unlists an instance nor puts its posts behind a warning."""
    if _instances(writing=True) is None:
        return _not_found()
    fields = _fields()
    key, raw_value = fields.get('key'), fields.get('value')
    value = _truthy(raw_value) if raw_value not in (None, '') else None
    if key not in INSTANCE_KEYS or fields.get('id') in (None, '') or value is None:
        return _refused('The given data was invalid.')
    row = _instance(fields.get('id'), writing=True)
    if row is None:
        return _not_found()
    if key != 'banned':
        return _refused(UNLISTED_INSTANCE if key == 'unlisted' else NO_FORM[key])
    if domain_for_host(row.domain) is not None:
        return _refused('A domain of this site cannot be blocked')
    if value and not _blocked(row.domain):
        shared_admin.block_instance(g.oauth_user, row.domain)
    elif not value and _blocked(row.domain):
        shared_admin.unblock_instance(g.oauth_user, row.domain)
    return jsonify(admin_instance(row))


# Stats: the admin home's counts, each as the person may see its page ---------------------------------------------

@bp.route('/api/admin/stats')
@require_oauth('read')
def pixelfed_admin_stats():
    """Pixelfed's admin summary: the open reports and the accounts the person's queue and users page list them, the
    instances page's rows if they may see it (else 0), and this domain's posts as NodeInfo publishes them. PieFed has
    no contact inbox and flags no autospam: none of either."""
    held = _held()
    if not held:
        return _not_found()
    queue, people, instances = _queue(), shared_admin.accounts(g.oauth_user) if 'administer all users' in held \
        else None, _instances()
    here = current_storefront()
    month_ago = utcnow() - timedelta(days=30)
    return jsonify({
        'contact': 0, 'contact_monthly': 0,
        'reports': queue.count() if queue is not None else 0,
        'reports_monthly': _queue('any').filter(Report.created_at > month_ago).count() if queue is not None else 0,
        'statuses': local_posts(federated=here.federates, instance_id=here.instance_id),
        'profiles': people.count() if people is not None else 0,
        'users': people.filter(User.ap_id.is_(None)).count() if people is not None else 0,
        'instances': instances.count() if instances is not None else 0,
        'autospam_count': 0,
    })
