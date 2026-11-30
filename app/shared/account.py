"""A person's own account through an app: a new password, the account deleted, two-factor login turned on and off
(owner instruction 2026-11-30, O5). Lemmy's v3 and v4 did these first; PeerTube's and Pixelfed's apps now do them through
the same code, so every API asks the same: the current password for a new password and for a deletion, counted in one
bucket per address whichever API asks; a code from the new secret to turn two-factor login on; the first account never
deleted. The web's settings pages are the model, made stricter where an app holds only a token (the web asks no current
password for a new one, an app does)."""
import pyotp

from app import db, limiter
from app.api.alpha.routes import is_trusted_request
from app.auth.util import totp_matched
from app.branding import current_branding
from app.ldap_utils import sync_user_to_ldap
from app.log_scrub import log_ldap_sync_failure
from app.models import User, UserTotpSecret
from app.onion_store import onion_store_needed, request_redis
from app.shared.auth import TOTP_LIMIT, TOTP_SCOPE
from app.user.routes import delete_own_account

PASSWORD_LIMIT = '20/hour'           # a current password is checked: the login's
PASSWORD_SCOPE = 'lemmy-change-password'
DELETE_SCOPE = 'lemmy-delete-account'
TOTP_PENDING_SECONDS = 600           # a secret generated waits this long for its first code
PASSWORD_LENGTH = (8, 129)           # the profile form's new password (app.user.forms.ProfileForm)


def _password_checked(user: User, password, scope: str) -> None:
    with limiter.shared_limit(PASSWORD_LIMIT, scope=scope, exempt_when=is_trusted_request):
        if not isinstance(password, str) or not user.check_password(password):
            raise Exception('incorrect_login')


def check_current_password(user: User, password) -> None:
    """The current password, as a change of the account's security asks it. Raises Exception('incorrect_login')."""
    _password_checked(user, password, PASSWORD_SCOPE)


def change_password(user: User, current, new, again=None) -> None:
    """A new password, after the current one, with the profile form's length rule; `again` must match when given.
    Setting a password ends every token the account had (User.set_password), and the directory is told. Raises
    Exception('incorrect_login'), ('passwords_do_not_match') or ('invalid_password')."""
    _password_checked(user, current, PASSWORD_SCOPE)
    if not isinstance(new, str) or (again is not None and new != again):
        raise Exception('passwords_do_not_match' if isinstance(new, str) else 'invalid_password')
    if not PASSWORD_LENGTH[0] <= len(new.strip()) <= PASSWORD_LENGTH[1]:
        raise Exception('invalid_password')
    user.set_password(new)
    db.session.commit()
    try:
        sync_user_to_ldap(user.user_name, user.email, new.strip())
    except Exception as failure:   # as the profile page: a directory that fails does not undo the change
        log_ldap_sync_failure(user.user_name, failure)


def delete_account(user: User, password) -> None:
    """The account deleted as its settings page deletes it (delete_own_account), after its password; never the first
    account. Raises Exception('incorrect_login') or ('couldnt_update_user')."""
    _password_checked(user, password, DELETE_SCOPE)
    if user.id == 1:
        raise Exception('couldnt_update_user')
    delete_own_account(user)


def _pending_key(user: User) -> str:
    return f'lemmy-totp-pending:{user.id}'


def totp_begin(user: User) -> tuple[str, str]:
    """A new two-factor secret, as the web's setup page makes one, kept (in the onion store over the onion) until a
    code from it turns it on: (the secret, its URL). Raises Exception('totp_already_enabled')."""
    if user.totp_secrets.count():
        raise Exception('totp_already_enabled')
    secret = pyotp.random_base32()
    with onion_store_needed():
        request_redis().set(_pending_key(user), secret, ex=TOTP_PENDING_SECONDS)
    return secret, pyotp.TOTP(secret).provisioning_uri(name=user.email or user.user_name,
                                                       issuer_name=current_branding().name)


def totp_pending(user: User) -> str | None:
    with onion_store_needed():
        pending = request_redis().get(_pending_key(user))
    return pending.decode() if isinstance(pending, bytes) else pending


def totp_enable(user: User, code) -> None:
    """Two-factor login on, by a code from the secret just generated; the code counts in every login's bucket.
    Raises Exception('missing_totp_secret') or ('incorrect_totp_token')."""
    with limiter.shared_limit(TOTP_LIMIT, scope=TOTP_SCOPE, exempt_when=is_trusted_request):
        secret = totp_pending(user)
        if secret is None:
            raise Exception('missing_totp_secret')
        if not isinstance(code, str) or not pyotp.TOTP(secret).verify(code.strip(), valid_window=1):
            raise Exception('incorrect_totp_token')
        totp_secret = UserTotpSecret(user_id=user.id)
        totp_secret.set_secret(secret)
        db.session.add(totp_secret)
        db.session.commit()
        with onion_store_needed():
            request_redis().delete(_pending_key(user))


def _totp_removed(user: User) -> None:
    UserTotpSecret.query.filter_by(user_id=user.id).delete()
    db.session.commit()


def totp_disable_by_code(user: User, code) -> None:
    """Two-factor login off, by a code from the person's own secret (Lemmy's). Raises Exception('incorrect_totp_token')."""
    with limiter.shared_limit(TOTP_LIMIT, scope=TOTP_SCOPE, exempt_when=is_trusted_request):
        if not isinstance(code, str) or not totp_matched(user, code.strip()):
            raise Exception('incorrect_totp_token')
        _totp_removed(user)


def totp_disable(user: User, password, code) -> None:
    """Two-factor login off, by the current password and a code from the person's own secret, so a stolen password
    alone does not take the second factor away (security review 2026-11-30; the web's page asks neither). Raises
    Exception('incorrect_login') or ('incorrect_totp_token')."""
    _password_checked(user, password, PASSWORD_SCOPE)
    totp_disable_by_code(user, code)
