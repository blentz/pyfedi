"""A person's account in Lemmy's API (spec 2026-11-10-lemmy-v3-design §7, W3b): signing up and out, the password, the
email check, two-factor login, deleting the account, its settings file and its uploads. Each is alpha's handler where
alpha has one, and otherwise the code the web's own page runs, with that page's rules: a password change and a
deletion also ask for the current password, which Lemmy's requests carry. No secret is logged; the only one answered
is the two-factor secret's URL, to the person setting it up, as the web's setup page shows it."""
import json

import pyotp
from flask import jsonify, request
from marshmallow import EXCLUDE

from app import db, limiter
from app.api.alpha.routes import is_trusted_request
from app.api.alpha.schema import UserMediaRequest, UserRegistrationRequest
from app.api.alpha.utils.user import get_user_captcha, get_user_media, post_user_logout, post_user_register
from app.api.alpha.views import user_view
from app.auth.util import confirm_email, password_reset_requested, totp_matched
from app.branding import current_branding
from app.ldap_utils import sync_user_to_ldap
from app.lemmy import arguments, bp, pictrs, shapes
from app.lemmy.errors import refusal
from app.lemmy.site import answer
from app.activitypub.util import lemmy_site_data
from app.federation_urls import federating_storefront
from app.log_scrub import log_ldap_sync_failure
from app.models import Role, RoleGrant, User, UserTotpSecret
from app.onion_store import onion_store_needed, request_redis
from app.roles import RoleError, revoke_grant
from app.user.routes import SETTINGS_IMPORT_MAX_BYTES, delete_own_account, export_user_settings, \
    queue_settings_import
from app.utils import authorise_api_user

REGISTER_LIMIT = '300 per day;10 per 5 minutes'   # the web form's and alpha's, a bucket of each API's own
CAPTCHA_LIMIT = '60 per hour'                      # alpha's: each one is a stored code
LOGOUT_LIMIT = '5/minute'                          # alpha's
RESET_LIMIT = '300 per day;10 per 5 minutes'       # the web's reset request
PASSWORD_LIMIT = '20/hour'                         # a current password is checked: the login's
TOTP_LIMIT = '300 per day;10 per 5 minutes'        # the web's two-factor login, a code checked each time
TOTP_PENDING_SECONDS = 600                         # a secret generated waits this long for its first code
PASSWORD_LENGTH = (8, 129)                         # the profile form's new password (app.user.forms.ProfileForm)


def _text(fields: dict, name: str) -> str:
    value = fields.get(name)
    if not isinstance(value, str) or not value.strip():
        raise Exception('invalid_request')
    return value


@bp.route('/api/v3/user/logout', methods=['POST'])
def logout():
    """The token is revoked (alpha's), in both APIs."""
    with limiter.limit(LOGOUT_LIMIT, scope='lemmy-logout', exempt_when=is_trusted_request):
        return jsonify(success=post_user_logout(arguments.auth())['success'])


@bp.route('/api/v3/user/register', methods=['POST'])
def register():
    """Alpha's registration, the web form's rules (Lemmy's names are alpha's): LoginResponse."""
    data = arguments.body(UserRegistrationRequest)
    with limiter.limit(REGISTER_LIMIT, scope='lemmy-register', exempt_when=is_trusted_request):
        return jsonify(post_user_register(data))


@bp.route('/api/v3/user/get_captcha')
def get_captcha():
    with limiter.limit(CAPTCHA_LIMIT, scope='lemmy-captcha', exempt_when=is_trusted_request):
        return jsonify(get_user_captcha())


@bp.route('/api/v3/user/change_password', methods=['PUT'])
def change_password():
    """A new password, after the current one: LoginResponse with a new token, since setting a password ends every
    token the account had (User.set_password). The profile form's length rule, and the directory is told."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    fields = arguments.fields()
    new, again, old = (_text(fields, name) for name in ('new_password', 'new_password_verify', 'old_password'))
    with limiter.limit(PASSWORD_LIMIT, scope='lemmy-change-password', exempt_when=is_trusted_request):
        if not user.check_password(old):
            raise Exception('incorrect_login')
    if new != again:
        raise Exception('passwords_do_not_match')
    if not PASSWORD_LENGTH[0] <= len(new.strip()) <= PASSWORD_LENGTH[1]:
        raise Exception('invalid_password')
    user.set_password(new)
    db.session.commit()
    try:
        sync_user_to_ldap(user.user_name, user.email, new.strip())
    except Exception as failure:   # as the profile page: a directory that fails does not undo the change
        log_ldap_sync_failure(user.user_name, failure)
    return jsonify(jwt=user.encode_jwt_token(), registration_created=False, verify_email_sent=False)


@bp.route('/api/v3/user/password_reset', methods=['POST'])
def password_reset():
    """The web's reset request: a link to the address's local account, if one has it. The answer is the same whether
    or not one does, so it tells nobody which addresses have accounts."""
    email = _text(arguments.fields(), 'email')
    with limiter.limit(RESET_LIMIT, scope='lemmy-password-reset', exempt_when=is_trusted_request):
        password_reset_requested(email)
    return jsonify(success=True)


@bp.route('/api/v3/user/password_change', methods=['POST'])
def password_change():
    """A password set by the emailed reset link's token, as the web's reset page sets it."""
    fields = arguments.fields()
    token, password, again = (_text(fields, name) for name in ('token', 'password', 'password_verify'))
    user = User.verify_reset_password_token(token)
    if user is None:
        return refusal('token_not_found')   # Lemmy's code, not the not_found an unknown object answers
    if password != again:
        raise Exception('passwords_do_not_match')
    user.set_password(password)
    db.session.commit()
    return jsonify(success=True)


@bp.route('/api/v3/user/verify_email', methods=['POST'])
def verify_email():
    """The emailed link's check, by its token: an account that has not paid has been sent no link (plan S13), and a
    banned one is refused, as on the web."""
    token = _text(arguments.fields(), 'token')
    user = User.query.filter_by(verification_token=token, registration_pending_since=None).first()
    if user is None:
        return refusal('token_not_found')
    if user.banned:
        raise Exception('site_ban')
    if not user.verified:
        confirm_email(user)
    return jsonify(success=True)


@bp.route('/api/v3/user/delete_account', methods=['POST'])
def delete_account():
    """The account deleted as its settings page deletes it, after the password. PieFed's deletion takes the account's
    content as the web's does, whatever `delete_content` says; the first account is never deleted."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    password = _text(arguments.fields(), 'password')
    with limiter.limit(PASSWORD_LIMIT, scope='lemmy-delete-account', exempt_when=is_trusted_request):
        if not user.check_password(password):
            raise Exception('incorrect_login')
    if user.id == 1:
        raise Exception('couldnt_update_user')
    delete_own_account(user)
    return jsonify(success=True)


@bp.route('/api/v3/user/export_settings')
def export_settings():
    """The settings file the web's export writes, which is Lemmy's format."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    return jsonify(json.loads(export_user_settings(user).getvalue()))


@bp.route('/api/v3/user/import_settings', methods=['POST'])
def import_settings():
    """A settings file (Lemmy's format, which the web's export also writes) imported in the background, as the web's
    import does, at most the size the web takes."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    fields = request.get_json(silent=True)   # as given, nulls and all: it is a file to store, not a request to load
    imported = json.dumps(fields).encode()
    if not isinstance(fields, dict) or not fields or len(imported) > SETTINGS_IMPORT_MAX_BYTES:
        raise Exception('invalid_request')
    queue_settings_import(user, imported)
    return jsonify(success=True)


@bp.route('/api/v3/user/leave_admin', methods=['POST'])
def leave_admin():
    """An admin gives up the Admin role. PieFed's rule (RB2) is that another admin takes it away, never its holder,
    so this is refused unless the account is the first, which may."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    grant = RoleGrant.query.join(Role, Role.id == RoleGrant.role_id).filter(RoleGrant.user_id == user.id,
                                                                           Role.built_in.is_(True)).first()
    if grant is None:
        raise Exception('not_an_admin')
    try:
        revoke_grant(user, grant)
    except RoleError:
        raise Exception('cannot_leave_admin')
    return answer(lemmy_site_data(federating_storefront()))


@bp.route('/api/v3/user/list_logins')
def list_logins():
    """PieFed keeps no list of the tokens it has issued (each is checked by its signature), so there is none to show."""
    authorise_api_user(arguments.auth())
    return jsonify([])


def _pending_key(user) -> str:
    return f'lemmy-totp-pending:{user.id}'


@bp.route('/api/v3/user/totp/generate', methods=['POST'])
def generate_totp():
    """A new two-factor secret for the person, as the web's setup page makes one, kept (in the onion store over the
    onion) until a code from it turns it on."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    if user.totp_secrets.count():
        raise Exception('totp_already_enabled')
    secret = pyotp.random_base32()
    with onion_store_needed():
        request_redis().set(_pending_key(user), secret, ex=TOTP_PENDING_SECONDS)
    url = pyotp.TOTP(secret).provisioning_uri(name=user.email or user.user_name, issuer_name=current_branding().name)
    return jsonify(totp_secret_url=url)


@bp.route('/api/v3/user/totp/update', methods=['POST'])
def update_totp():
    """Two-factor login on, by a code from the secret just generated, or off, by a code from the person's own."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    fields = arguments.fields()
    code, enabled = _text(fields, 'totp_token').strip(), fields.get('enabled')
    if not isinstance(enabled, bool):
        raise Exception('invalid_request')
    with limiter.limit(TOTP_LIMIT, scope='lemmy-totp', exempt_when=is_trusted_request):
        if enabled:
            with onion_store_needed():
                pending = request_redis().get(_pending_key(user))
            if pending is None:
                raise Exception('missing_totp_secret')
            secret = pending.decode() if isinstance(pending, bytes) else pending
            if not pyotp.TOTP(secret).verify(code, valid_window=1):
                raise Exception('incorrect_totp_token')
            totp_secret = UserTotpSecret(user_id=user.id)
            totp_secret.set_secret(secret)
            db.session.add(totp_secret)
            db.session.commit()
            with onion_store_needed():
                request_redis().delete(_pending_key(user))
        else:
            if not totp_matched(user, code):
                raise Exception('incorrect_totp_token')
            UserTotpSecret.query.filter_by(user_id=user.id).delete()
            db.session.commit()
    return jsonify(enabled=enabled)


def media_view(url: str, person: dict, owner_id: int) -> dict:
    """LocalImageView of an upload: its alias is the signed name /pictrs/image serves it by (app.lemmy.pictrs). PieFed
    keeps no date for an upload."""
    token = pictrs.signed(url)
    return {'local_image': {'local_user_id': owner_id, 'pictrs_alias': token, 'pictrs_delete_token': token,
                            'published': shapes.EPOCH}, 'person': shapes.person(person)}


@bp.route('/api/v3/account/list_media')
def list_media():
    """The person's own uploads (alpha's media list)."""
    user = authorise_api_user(arguments.auth(), return_type='model')
    data = UserMediaRequest().load(arguments.query(('page', 'limit')), unknown=EXCLUDE)
    person = user_view(user=user, variant=1)
    return jsonify(images=[media_view(row['url'], person, user.id)
                           for row in get_user_media(arguments.auth(), data)['media']])


@bp.route('/api/v3/user/donation_dialog_shown', methods=['POST'])
def donation_dialog_shown():
    """PieFed shows no Lemmy donation dialog, so there is nothing to mark: the dialog only hides (spec §3)."""
    authorise_api_user(arguments.auth())
    return jsonify(success=True)
