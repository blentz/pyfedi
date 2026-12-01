"""Pixelfed's in-app sign-up, its API half (ruling R5; Pixelfed v0.15.2's AppRegisterController::verifyCode and
onboarding): the app checks the code mailed by the web step (app.main.app_signup), then sends it again with a username,
a name and a password, and gets an account and a token.

- POST /api/auth/app-code-verify (`email`, `verify_code`): `{"status": "success"}` or `{"status": "error"}`; 429 once
  the code's tries are used up (app.shared.signup_code).
- POST /api/auth/onboarding (`email`, `verify_code`, `username`, `name`, `password`; `client_id`, `client_secret`,
  `scope` from an app that registered itself): the account is made by `register_user_from_api` under the web form's
  rules (the address counts as checked: the code came back from it), and a token is issued only for an account that
  may sign in now (`tokens.usable_user`): verified, no application waiting, not banned. Otherwise the account is made
  and the answer is Pixelfed's `account_created_token_failed`, telling the person to sign in later. Without a client,
  as Pixelfed's older path, a client of the person's own is registered and its id and secret are answered with the
  token, which its app keeps for refreshing.

Not offered (404, as a Pixelfed with it off) where the web's form takes no sign-ups (`signup_code.offered`), nor to
someone signed in. The display name is set after the account is made, as the profile page sets it."""
import time

from flask import jsonify, request
from werkzeug.exceptions import HTTPException

from app import db, limiter
from app.api.alpha.routes import is_trusted_request
from app.auth.util import register_user_from_api
from app.mastodon import bp
from app.mastodon.entities import account
from app.models import OAuthApp
from app.oauth_scopes import ADMIN_SCOPES, SCOPES
from app.oauth_server import tokens
from app.shared import signup_code
from app.storefront import current_storefront
from app.user.profile_text import set_profile_text

DEFAULT_SCOPES = ('read', 'write', 'follow', 'push')   # Pixelfed's
TOKEN_SECONDS = 31536000   # tokens here do not expire; the app wants a lifetime, and refreshes after it
MAX_NAME = 50              # Pixelfed's max_name_length
APP_REDIRECT = 'pixelfed://login'   # what the app records as its client's redirect
REGISTER_LIMIT = '300 per day;10 per 5 minutes'   # per IP: the web form's


def _closed():
    return jsonify({'error': 'Signing up in the app is not offered here: sign up on the web'}), 404


def _fields() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else request.form.to_dict()


def _text(fields: dict, name: str) -> str:
    value = fields.get(name)
    return value.strip() if isinstance(value, str) else ''


def _invalid(field: str, message: str):
    """Laravel's validation answer, as Pixelfed's own refusals are."""
    return jsonify({'status': 'error', 'message': message, 'errors': {field: [message]}}), 422


def _signed_in() -> bool:
    return request.headers.get('Authorization', '').startswith('Bearer ')


def _code_fields(fields: dict):
    address, code = signup_code.normalised(fields.get('email')), _text(fields, 'verify_code')
    if not address or '@' not in address:
        return None, None, _invalid('email', 'The email field must be a valid email address.')
    if len(code) != 6 or not code.isdigit():
        return None, None, _invalid('verify_code', 'The verify code field must be 6 digits.')
    return address, code, None


@bp.route('/api/auth/app-code-verify', methods=['POST'])
def app_code_verify():
    if not signup_code.offered() or _signed_in():
        return _closed()
    address, code, refusal = _code_fields(_fields())
    if refusal is not None:
        return refusal
    outcome = signup_code.check_code(address, code)
    if outcome == signup_code.LOCKED:
        return jsonify({'status': 'error', 'message': 'Too many verification attempts. Please request a new code.'}), 429
    return jsonify({'status': 'success' if outcome == signup_code.VALID else 'error'})


def _client(fields: dict):
    """The app's own client and the scopes asked of it, or (None, None, refusal); (None, scopes, None) for none."""
    client_id, secret = _text(fields, 'client_id'), _text(fields, 'client_secret')
    if not client_id and not secret:
        return None, list(DEFAULT_SCOPES), None
    asked = [name for name in _text(fields, 'scope').replace('+', ' ').split() if name] or list(DEFAULT_SCOPES)
    asked = list(dict.fromkeys(asked))
    registered = OAuthApp.query.filter_by(client_id=client_id).first() if client_id else None
    if any(name not in SCOPES or name in ADMIN_SCOPES for name in asked) or \
            (registered is not None and any(name not in registered.scope.split() for name in asked)):
        return None, None, (jsonify({'status': 'error', 'code': 'invalid_scope', 'message': 'Invalid scope.'}), 422)
    if registered is None or not registered.check_client_secret(secret):
        return None, None, (jsonify({'status': 'error', 'code': 'invalid_client',
                                     'message': 'Invalid client credentials.'}), 401)
    return registered, asked, None


@bp.route('/api/auth/onboarding', methods=['POST'])
def onboarding():
    if not signup_code.offered() or _signed_in():
        return _closed()
    fields = _fields()
    address, code, refusal = _code_fields(fields)
    if refusal is not None:
        return refusal
    name = _text(fields, 'name')
    if len(name) > MAX_NAME:
        return _invalid('name', f'The name field must not be greater than {MAX_NAME} characters.')
    registered, scopes, refusal = _client(fields)
    if refusal is not None:
        return refusal
    outcome = signup_code.check_code(address, code)
    if outcome == signup_code.LOCKED:
        return jsonify({'status': 'error', 'code': 'locked',
                        'message': 'Too many verification attempts. Please request a new code.'}), 429
    if outcome != signup_code.VALID:
        return jsonify({'status': 'error', 'code': 'invalid_code', 'message': 'Invalid or expired verification code.'})
    password = fields.get('password') if isinstance(fields.get('password'), str) else ''
    data = {'username': _text(fields, 'username'), 'email': address, 'password': password,
            'password_verify': password, 'answer': signup_code.answer_for(address)}
    try:
        with limiter.shared_limit(REGISTER_LIMIT, scope='app-signup-register', exempt_when=is_trusted_request):
            user, _answer, usable = register_user_from_api(data, address_checked=True, captcha_checked=True)
    except HTTPException:
        raise
    except Exception as refused:   # the web form's refusals, each a bare Exception carrying its reason
        reason = str(refused)
        field = reason.split(':', 1)[0] if ':' in reason else 'username'
        return _invalid({'user_name': 'username', 'real_email': 'email'}.get(field, field), reason)
    signup_code.code_used(address)
    if name:
        set_profile_text(user, name, None)
    if not (usable and tokens.usable_user(user)):   # made, but not yet able to sign in (an application waits, or the address is banned)
        return jsonify({'status': 'error', 'code': 'account_created_token_failed',
                        'message': 'Your account was created but we could not sign you in automatically. Please sign in '
                                   'with your email and password once it can be used.'})
    answer = {'status': 'success', 'domain': current_storefront().domain, 'token_type': 'Bearer',
              'expires_in': TOKEN_SECONDS, 'scope': scopes,
              'user': {'pid': str(user.id), 'username': user.user_name}}
    if registered is None:   # Pixelfed's older path: a client of the person's own, its secret answered once
        registered, secret = tokens.register_app('Pixelfed', [APP_REDIRECT], ' '.join(scopes), None)
        answer['client_secret'] = secret
    access, refresh = tokens.issue_token(registered, user, ' '.join(scopes))
    db.session.refresh(user)
    answer.update(access_token=access, refresh_token=refresh, client_id=registered.client_id,
                  created_at=int(time.time()), account=account(user, user.id, with_source=True))
    return jsonify(answer)
