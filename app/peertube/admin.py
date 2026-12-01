"""PeerTube's administration, where PieFed's admin pages do the same (owner instruction 2026-11-30; spec
2026-11-30-peertube-pixelfed-completion §3.5): the users, the registration requests, the reports (abuses) and the
server blocklist of servers. The rest stays refused in app.peertube.absent.

As Mastodon's admin API (app.mastodon.admin), a token reaches it only with the admin scopes, which are granted to a
person holding the role they map to and reach no further than that role's permissions (app.oauth_server.admin_scopes);
each route then asks its web page's permission on the row acted on and writes through that page's code
(app.shared.admin, app.shared.registration, app.shared.report, the profile's ban). PeerTube's own password grant asks
for no scope, so its local client's tokens never reach here (spec §7 O12)."""
from flask import g, jsonify, request
from sqlalchemy import asc, desc, func, or_
from werkzeug.datastructures import MultiDict

from app import db
from app.admin.forms import AddUserForm
from app.admin.routes import delete_user_account
from app.admin.scope import creatable_domains
from app.constants import REPORT_STATUS_FILTERS, SRC_API
from app.local_names import local_named
from app.local_only import found_here
from app.models import BannedInstances, Report, User, UserRegistration
from app.oauth_server.admin_scopes import admin_permissions
from app.peertube import bp, entities
from app.peertube.abuses import PENDING, STATE_FILTER, STATES
from app.peertube.auth import failure, signed_in
from app.peertube.entities import not_found, problem
from app.peertube.me import me
from app.peertube.videos import UNLIMITED
from app.utils import finalize_user_setup
from app.permissions import ban_refusal, may_act_on_user, unban_refusal, user_access
from app.shared import admin as shared_admin
from app.shared import user as shared_user
from app.shared.registration import approve_registration, deny_registration
from app.shared.report import admin_refusal, delete_report, ignore_report, may_delete, reopen_report, resolve_report
from app.storefront import current_storefront, default_domain, domain_for_host, normalise_host
from app.utils import Authorised

USER_SORTS = {'createdAt': (asc, User.created), '-createdAt': (desc, User.created),
              'username': (asc, User.user_name), '-username': (desc, User.user_name)}
REGISTRATION_STATES = {0: {'id': 1, 'label': 'Pending'}, 1: {'id': 3, 'label': 'Accepted'}}
ACCEPTED, REJECTED, PENDING_STATE = 3, 2, 1   # PeerTube's abuse states a moderator sets


def _may(permission: str, writing: bool) -> bool:
    return permission in admin_permissions(g.oauth_token.scope, g.oauth_user, writing)


def _forbidden():
    return problem(403, 'forbidden', 'You do not have the right to do this')


def _fields() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else request.form.to_dict()


def _text(value, limit: int = 3000) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ''


# Users: the admin users page ('administer all users'), the profile's ban, the users page's delete -------------------

def admin_user(person: User) -> dict:
    """PeerTube's User as its admin sees one: the person's own view (app.peertube.me), with the address the users page
    shows and whether the account is banned."""
    entity = me(person, with_email=True)
    entity.update({'blocked': bool(person.banned), 'emailVerified': bool(person.verified)})
    return entity


@bp.route('/api/v1/users')
@signed_in('admin:read')
def admin_users():
    """The local accounts the admin users page lists the person, by PeerTube's search, ban filter and sort."""
    people = shared_admin.accounts(g.oauth_user) if _may('administer all users', False) else None
    if people is None:
        return _forbidden()
    people = people.filter(User.ap_id.is_(None))
    if (search := request.args.get('search', '').strip()):
        people = people.filter(or_(User.user_name.ilike(f'%{search}%'), User.email.ilike(f'%{search}%')))
    if request.args.get('blocked') in ('true', 'false'):
        people = people.filter(User.banned.is_(request.args['blocked'] == 'true'))
    order, column = USER_SORTS.get(request.args.get('sort', '-createdAt'), USER_SORTS['-createdAt'])
    return entities.paged(people.order_by(order(column), order(User.id)), admin_user)


def _administered(user_id: int, permission: str = 'administer all users', writing: bool = False):
    if not _may(permission, writing):
        return None, _forbidden()
    person = found_here(User, user_id)
    if person is None or person.deleted or not person.is_local() or \
            not user_access('administer all users', g.oauth_user.id, on=person):
        return None, not_found()
    return person, None


@bp.route('/api/v1/users/<int:user_id>')
@signed_in('admin:read')
def admin_user_one(user_id):
    person, refusal = _administered(user_id)
    return refusal or jsonify(admin_user(person))


USER_ROLE = 2   # PeerTube's role of an account with no role: the only one an API may give (roles are granted on the web)


@bp.route('/api/v1/users', methods=['POST'])
@signed_in('admin:write')
def admin_user_create():
    """The add user page (AddUserForm's rules, app.shared.admin's write), on this storefront's domain, by someone who
    may add an account there, set up as the page sets one up. PeerTube's role must be User: roles are granted on the web
    (RB5). Quotas other than unlimited are refused, as PieFed keeps none per account."""
    if not _may('administer all users', True):
        return _forbidden()
    home = next((row for row in creatable_domains(g.oauth_user) if row.id == current_storefront().id), None)
    if home is None:
        return _forbidden()
    fields = _fields()
    if str(fields.get('role', USER_ROLE)) != str(USER_ROLE):
        return problem(403, 'forbidden', 'Roles are granted on the web')
    if any(fields.get(name) not in (None, UNLIMITED, str(UNLIMITED)) for name in ('videoQuota', 'videoQuotaDaily')):
        return problem(400, 'invalid_request', 'PieFed keeps no video quota per account')
    password = fields.get('password') if isinstance(fields.get('password'), str) else ''
    form = AddUserForm(formdata=MultiDict({
        'user_name': fields.get('username') if isinstance(fields.get('username'), str) else '',
        'email': fields.get('email') if isinstance(fields.get('email'), str) else '', 'password': password,
        'password2': password, 'site_domain': str(home.id or 0), 'ignore_bots': '0', 'hide_nsfw': '1',
        'hide_nsfl': '1',
    }), meta={'csrf': False})
    form.site_domain.choices = [(home.id or 0, home.domain)]   # 0: an install's synthesised default, as the page's
    if not form.validate():
        field, errors = next(iter(form.errors.items()))
        taken = any(word in str(errors[0]).lower() for word in ('exists', 'taken', 'in use'))
        return problem(409 if taken else 400, 'conflict' if taken else 'invalid_request', f'{field}: {errors[0]}')
    person = User()
    shared_admin.fill_new_account(person, form)
    shared_admin.save_new_account(person, form)
    return jsonify({'user': {'id': person.id, 'account': {'id': person.id}}})


@bp.route('/api/v1/users/<int:user_id>', methods=['PUT'])
@signed_in('admin:write')
def admin_user_update(user_id):
    """The admin edit page's change of what PeerTube's edit carries: `emailVerified` (the page's "Email address is
    verified", setting the account up as the page does). The address, the role and the quotas are what they are: a
    change to any is refused, as the edit page changes none of them."""
    person, refusal = _administered(user_id, writing=True)
    if refusal:
        return refusal
    if not may_act_on_user(g.oauth_user, person, 'administer all users'):   # RB6, as the edit page
        return _forbidden()
    fields = _fields()
    if fields.get('email') not in (None, person.email):
        return problem(400, 'invalid_request', 'An address is changed by its owner')
    if fields.get('role') not in (None, admin_user(person)['role']['id']):
        return problem(403, 'forbidden', 'Roles are granted on the web')
    if any(fields.get(name) not in (None, UNLIMITED, str(UNLIMITED)) for name in ('videoQuota', 'videoQuotaDaily')):
        return problem(400, 'invalid_request', 'PieFed keeps no video quota per account')
    if isinstance(fields.get('emailVerified'), bool) and fields['emailVerified'] != bool(person.verified):
        if fields['emailVerified']:
            finalize_user_setup(person)
        person.verified = fields['emailVerified']
        db.session.commit()
    return '', 204


@bp.route('/api/v1/users/<int:user_id>', methods=['DELETE'])
@signed_in('admin:write')
def admin_user_delete(user_id):
    """The admin users page's delete: never the first account, only by someone who administers this one."""
    person, refusal = _administered(user_id, writing=True)
    if refusal:
        return refusal
    if not shared_admin.may_delete_account(g.oauth_user, person):
        return _forbidden()
    delete_user_account(person, g.oauth_user)
    return '', 204


@bp.route('/api/v1/users/<int:user_id>/block', methods=['POST'])
@signed_in('admin:write')
def admin_user_block(user_id):
    """The profile's ban, by its rule, with PeerTube's `reason`; content is kept, as PeerTube's block keeps it."""
    person, refusal = _administered(user_id, 'ban users', writing=True)
    if refusal:
        return refusal
    why = ban_refusal(g.oauth_user, person)
    if why is not None:
        return _forbidden() if why == 'forbidden' else problem(400, 'invalid_request', why)
    try:
        shared_user.ban_user({'person_id': person.id, 'ban_ip_address': False, 'purge_content': False,
                              'reason': _text(_fields().get('reason'), 250)}, SRC_API, Authorised(g.oauth_user))
    except Exception as error:
        return failure(error)
    return '', 204


@bp.route('/api/v1/users/<int:user_id>/unblock', methods=['POST'])
@signed_in('admin:write')
def admin_user_unblock(user_id):
    """The profile's unban, by its rule ('ban users')."""
    person, refusal = _administered(user_id, 'ban users', writing=True)
    if refusal:
        return refusal
    why = unban_refusal(g.oauth_user, person)
    if why is not None:
        return _forbidden() if why == 'forbidden' else problem(400, 'invalid_request', why)
    if person.banned:
        shared_user.unban_user({'person_id': person.id}, SRC_API, Authorised(g.oauth_user))
    return '', 204


# Registration requests: the approve registrations page ('approve registrations') --------------------------------------

def registration(row: UserRegistration) -> dict:
    """PeerTube's UserRegistration for an application. A denied one is gone with its account, so none is Rejected."""
    person = row.user
    when = entities.timestamp(row.created_at)
    return {'id': row.id, 'state': REGISTRATION_STATES.get(row.status, REGISTRATION_STATES[0]),
            'registrationReason': row.answer or '', 'moderationResponse': None, 'username': person.user_name,
            'email': person.email or '', 'emailVerified': bool(person.verified),
            'accountDisplayName': person.display_name(), 'channelHandle': None, 'channelDisplayName': None,
            'createdAt': when, 'updatedAt': entities.timestamp(row.approved_at or row.created_at),
            'user': {'id': person.id} if row.status != 0 else None}


@bp.route('/api/v1/users/registrations')
@signed_in('admin:read')
def admin_registrations():
    applied = shared_admin.applications(g.oauth_user) if _may('approve registrations', False) else None
    if applied is None:
        return _forbidden()
    if (search := request.args.get('search', '').strip()):
        applied = applied.filter(or_(User.user_name.ilike(f'%{search}%'), User.email.ilike(f'%{search}%')))
    order = asc if request.args.get('sort') == 'createdAt' else desc
    return entities.paged(applied.order_by(order(UserRegistration.created_at), order(UserRegistration.id)),
                          registration)


@bp.route('/api/v1/users/registrations/<int:registration_id>/<any(accept, reject):_kind>', methods=['POST'])
@signed_in('admin:write')
def admin_registration_decided(registration_id, _kind):
    """The queue's approve or deny (app.shared.registration), of a waiting application. PeerTube's moderation
    response is not kept, and a denial removes the account, as the queue's does."""
    if not _may('approve registrations', True):
        return _forbidden()
    row = db.session.get(UserRegistration, registration_id)
    applicant = found_here(User, row.user_id) if row is not None else None
    if applicant is None or not shared_admin.may_decide_application(g.oauth_user, applicant):
        return not_found()
    decided = (approve_registration if _kind == 'accept' else deny_registration)(applicant, g.oauth_user)
    return ('', 204) if decided else problem(400, 'invalid_request', 'This registration is not pending')


@bp.route('/api/v1/users/registrations/<int:registration_id>', methods=['DELETE'])
@signed_in('admin:write')
def admin_registration_delete(registration_id):
    """A decided application's record removed. One still waiting is refused: with its record gone the account would
    sign in unapproved."""
    if not _may('approve registrations', True):
        return _forbidden()
    applied = shared_admin.applications(g.oauth_user)
    row = applied.filter(UserRegistration.id == registration_id).first() if applied is not None else None
    if row is None:
        return not_found()
    if row.status <= 0:
        return problem(409, 'conflict', 'Accept or reject this registration first')
    db.session.delete(row)
    db.session.commit()
    return '', 204


# Reports: the admin reports queue ('administer all users') -----------------------------------------------------------

def admin_abuse(row: Report) -> dict:
    """PeerTube's Abuse as its moderators see it: the account that filed it and the account it is about."""
    reporter = shared_admin.shown_reporter(row)   # none for one hidden here, as the web's queue shows it
    flagged = db.session.get(User, row.suspect_user_id) if row.suspect_user_id else None
    return {'id': row.id, 'reason': row.description or row.reasons or '', 'predefinedReasons': [],
            'reporterAccount': entities.account(reporter) if reporter is not None else None,
            'state': STATES.get(row.status, PENDING), 'moderationComment': None, 'video': None, 'comment': None,
            'flaggedAccount': entities.account(flagged) if flagged is not None else None,
            'countReportsForReporter': None, 'countReportsForReportee': None, 'countMessages': 0,
            'createdAt': entities.timestamp(row.created_at),
            'updatedAt': entities.timestamp(row.updated or row.created_at)}


QUEUE_STATES = {'1': 'open', '2': 'ignored', '3': 'resolved'}   # PeerTube's abuse state as the queue's filter


@bp.route('/api/v1/abuses')
@signed_in('admin:read')
def admin_abuses():
    """The admin reports queue, by PeerTube's state (every state unless asked), newest first."""
    queue = shared_admin.reports(g.oauth_user, QUEUE_STATES.get(request.args.get('state', ''), 'any')) \
        if _may('administer all users', False) else None
    if queue is None:
        return _forbidden()
    if (wanted := request.args.get('id', '')).isdigit() and len(wanted) <= 9:
        queue = queue.filter(Report.id == int(wanted))
    return entities.paged(queue, admin_abuse)


@bp.route('/api/v1/abuses/<int:abuse_id>', methods=['PUT'])
@signed_in('admin:write')
def admin_abuse_update(abuse_id):
    """A moderator's decision, as the queue's: Accepted is its resolve (with the comment as the modlog's note),
    Rejected its ignore, both of an open report; Pending reopens a closed one (the queue's Reopen)."""
    if not _may('administer all users', True):
        return _forbidden()
    report = shared_admin.report_of(g.oauth_user, abuse_id)
    if report is None:
        return not_found()
    if admin_refusal(g.oauth_user, report) is not None:   # oneself, or an account above them (RB6)
        return _forbidden()
    fields = _fields()
    state = fields.get('state')
    is_open = report.status in REPORT_STATUS_FILTERS['open']
    if state == PENDING_STATE and not is_open:
        reopen_report(report, g.oauth_user)
        return '', 204
    if state not in (ACCEPTED, REJECTED) or not is_open:
        return problem(400, 'invalid_request', 'An open report is accepted or rejected, a closed one reopened')
    if state == ACCEPTED:
        resolve_report(report, also_resolve_others=False, actor=g.oauth_user,
                       note=_text(fields.get('moderationComment'), 250))
    else:
        ignore_report(report, g.oauth_user)
    return '', 204


@bp.route('/api/v1/abuses/<int:abuse_id>', methods=['DELETE'])
@signed_in('admin:write')
def admin_abuse_delete(abuse_id):
    """The queue's delete of a report, which keeps it as evidence (app.shared.report.delete_report): an
    instance-wide holder's alone, never of a report about themselves or an account above them."""
    if not _may('administer all users', True):
        return _forbidden()
    report = shared_admin.report_of(g.oauth_user, abuse_id)
    if report is None:
        return not_found()
    if not may_delete(g.oauth_user) or admin_refusal(g.oauth_user, report) is not None:
        return _forbidden()
    delete_report(report, g.oauth_user)
    return '', 204


# The server's blocked accounts: the profile's ban of an account, of any server ('ban users') -----------------------

def _named_account(name: str) -> User | None:
    """The account PeerTube's `accountName` names (`name`, or `name@host`), as shown here; nothing is fetched."""
    name = (name or '').strip().lstrip('@').lower()
    if not name or len(name) > 255:
        return None
    if '@' in name and domain_for_host(name.split('@', 1)[1]) is None:
        person = User.query.filter(func.lower(User.ap_id) == name, User.deleted.is_(False)).first()
    else:
        local, _sep, host = name.partition('@')
        person = User.query.filter(User.ap_id.is_(None), User.deleted.is_(False),
                                   local_named(User, local, domain_for_host(host) if host else default_domain())).first()
    return found_here(User, person.id) if person is not None else None


def account_block(person: User) -> dict:
    """PeerTube's AccountBlock: the account the server blocks, by the first account, which speaks for it."""
    return {'byAccount': entities.account(db.session.get(User, 1)), 'blockedAccount': entities.account(person),
            'createdAt': entities.timestamp(person.created or entities.EPOCH)}


@bp.route('/api/v1/server/blocklist/accounts')
@signed_in('admin:read')
def admin_account_blocks():
    """The banned accounts the users page lists the person."""
    people = shared_admin.accounts(g.oauth_user) if _may('ban users', False) else None
    if people is None:
        return _forbidden()
    people = people.filter(User.banned.is_(True))
    if (search := request.args.get('search', '').strip()):
        people = people.filter(User.user_name.ilike(f'%{search}%'))
    order = asc if request.args.get('sort') == 'createdAt' else desc
    return entities.paged(people.order_by(order(User.created), order(User.id)), account_block)


@bp.route('/api/v1/server/blocklist/accounts', methods=['POST'])
@signed_in('admin:write')
def admin_account_block():
    """The profile's ban of the account named, by its rule; content kept."""
    if not _may('ban users', True):
        return _forbidden()
    person = _named_account(_fields().get('accountName') if isinstance(_fields().get('accountName'), str) else '')
    if person is None:
        return not_found()
    if person.banned:
        return problem(409, 'already_exists', 'This account is already blocked')
    why = ban_refusal(g.oauth_user, person)
    if why is not None:
        return _forbidden() if why == 'forbidden' else problem(400, 'invalid_request', why)
    shared_user.ban_user({'person_id': person.id, 'ban_ip_address': False, 'purge_content': False, 'reason': ''},
                         SRC_API, Authorised(g.oauth_user))
    return '', 204


@bp.route('/api/v1/server/blocklist/accounts/<account_name>', methods=['DELETE'])
@signed_in('admin:write')
def admin_account_unblock(account_name):
    if not _may('ban users', True):
        return _forbidden()
    person = _named_account(account_name)
    if person is None or not person.banned:
        return not_found()
    why = unban_refusal(g.oauth_user, person)
    if why is not None:
        return _forbidden() if why == 'forbidden' else problem(400, 'invalid_request', why)
    shared_user.unban_user({'person_id': person.id}, SRC_API, Authorised(g.oauth_user))
    return '', 204


# The server blocklist of servers: the federation page's blocklist ('change instance settings') ---------------------

def _may_federate(writing: bool) -> bool:
    return _may('change instance settings', writing) and shared_admin.may_change_federation(g.oauth_user)


def server_block(row: BannedInstances) -> dict:
    """PeerTube's ServerBlock: the admin who made it, when the bare name the page keeps names a default-domain
    account, else the first account, which speaks for the instance."""
    # the page keeps a bare name: the default domain's account of that name, as NNTP reads a bare name
    by = User.query.filter(User.ap_id.is_(None), User.deleted.is_(False),
                           local_named(User, row.initiator, default_domain())).first() if row.initiator else None
    return {'byAccount': entities.account(by or db.session.get(User, 1)), 'blockedServer': {'host': row.domain},
            'createdAt': entities.timestamp(row.created_at)}


@bp.route('/api/v1/server/blocklist/servers')
@signed_in('admin:read')
def admin_server_blocks():
    if not _may_federate(False):
        return _forbidden()
    blocks = shared_admin.instance_blocks()
    if (search := request.args.get('search', '').strip()):
        blocks = blocks.filter(BannedInstances.domain.ilike(f'%{search}%'))
    order = asc if request.args.get('sort') == 'createdAt' else desc
    return entities.paged(blocks.order_by(order(BannedInstances.created_at), order(BannedInstances.id)), server_block)


@bp.route('/api/v1/server/blocklist/servers', methods=['POST'])
@signed_in('admin:write')
def admin_server_block():
    """A server added to the federation page's blocklist, as its save adds one (its modlog entry and its cache)."""
    if not _may_federate(True):
        return _forbidden()
    domain = shared_admin.normalised_domain(_fields().get('host'))
    if domain is None:
        return problem(400, 'invalid_request', 'host is not a host')
    if domain_for_host(domain) is not None:
        return problem(400, 'invalid_request', 'A host of this site cannot be blocked')
    if shared_admin.instance_blocks().filter(BannedInstances.domain == domain).first() is not None:
        return problem(409, 'already_exists', 'This server is already blocked')
    shared_admin.block_instance(g.oauth_user, domain)
    return '', 204


@bp.route('/api/v1/server/blocklist/servers/<domain>', methods=['DELETE'])
@signed_in('admin:write')
def admin_server_unblock(domain):
    if not _may_federate(True):
        return _forbidden()
    host = normalise_host(domain.strip()) if domain.strip() else ''
    if not host or shared_admin.instance_blocks().filter(BannedInstances.domain == host).first() is None:
        return not_found()
    shared_admin.unblock_instance(g.oauth_user, host)
    return '', 204
