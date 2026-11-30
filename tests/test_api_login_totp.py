"""Every API password login asks an account with two-factor authentication for its code (owner ruling).

Lemmy's v3 and v4 logins asked it already (tests/test_lemmy_site.py); alpha's `/api/alpha/user/login` logged such an
account in with its password alone. The rule now
lives in `app.shared.auth.log_in_with_password`, which every one of them calls, and the codes tried are counted in
one bucket per address whichever login they reach (`TOTP_SCOPE`).

Each protocol takes the code its own way and refuses in its own shape:
- alpha: the `totp_2fa_token` field, Lemmy's name; `missing_totp_token` / `incorrect_totp_token` as its message.
"""
import time

import pyotp
import pytest

from app import db, limiter
from app.api.alpha.schema import UserLoginRequest
from app.models import UserTotpSecret
from app.shared.auth import log_in_with_password
from tests.factories import make_user

PASSWORD = 'a-good-password'
AWAY = {'environ_base': {'REMOTE_ADDR': '203.0.113.9'}}   # 127.0.0.1 is trusted, so never limited


def _person(name, two_factor=True):
    person = make_user(None, name, local=True)
    person.set_password(PASSWORD)
    db.session.commit()
    if not two_factor:
        return person, None
    secret = pyotp.random_base32()
    stored = UserTotpSecret(user_id=person.id)
    stored.set_secret(secret)
    db.session.add(stored)
    db.session.commit()
    return person, pyotp.TOTP(secret)


def _wrong(totp) -> str:
    """A six-digit code that is none of the codes accepted now, or a step either side (and a step beyond, for a test
    that crosses a step boundary)."""
    now = time.time()
    taken = {totp.at(now + 30 * step) for step in range(-2, 3)}
    return next(code for code in ('123456', '654321', '111111', '222222', '333333', '444444') if code not in taken)


@pytest.fixture
def world(app, api_baseline, monkeypatch):
    monkeypatch.setitem(app.config, 'ENABLE_ALPHA_API', 'true')
    return {'client': app.test_client(), 'flask': app}


# alpha -------------------------------------------------------------------------------------------------------------

def _alpha(client, name, code=None, **kwargs):
    body = {'username': name, 'password': PASSWORD}
    if code is not None:
        body['totp_2fa_token'] = code
    return client.post('/api/alpha/user/login', json=body, **kwargs)


def _alpha_refused(response, message, status=400):
    assert response.status_code == status, response.get_data(as_text=True)
    body = response.get_json()
    assert body['message'] == message and 'jwt' not in body


def test_alpha_takes_the_code_in_its_schema():
    loaded = UserLoginRequest().load({'username': 'someone', 'password': 'pw', 'totp_2fa_token': '123456'})
    assert loaded['totp_2fa_token'] == '123456'
    assert 'totp_2fa_token' not in UserLoginRequest().load({'username': 'someone', 'password': 'pw'})
    assert UserLoginRequest().fields['totp_2fa_token'].required is False


@pytest.mark.parametrize('code', [None, '', '   '])
def test_alpha_without_the_code_is_missing_totp_token(world, code):
    _person('alphamissing')
    _alpha_refused(_alpha(world['client'], 'alphamissing', code), 'missing_totp_token')


def test_alpha_with_a_wrong_code_is_incorrect_totp_token(world):
    _person_, totp = _person('alphawrong')
    _alpha_refused(_alpha(world['client'], 'alphawrong', _wrong(totp)), 'incorrect_totp_token')


def test_alpha_with_the_right_code_logs_in(world):
    person, totp = _person('alpharight')
    response = _alpha(world['client'], 'alpharight', f' {totp.now()} ')
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.get_json()['jwt']
    assert UserTotpSecret.query.filter_by(user_id=person.id).one().last_used_at is not None


@pytest.mark.parametrize('code', [None, '123456'])
def test_alpha_without_two_factor_ignores_any_code(world, code):
    _person('alphaplain', two_factor=False)
    response = _alpha(world['client'], 'alphaplain', code)
    assert response.status_code == 200, response.get_data(as_text=True)


def test_alpha_a_wrong_password_is_still_incorrect_login_whatever_the_code(world):
    _person_, totp = _person('alphapassword')
    response = world['client'].post('/api/alpha/user/login', json={'username': 'alphapassword', 'password': 'wrong',
                                                                  'totp_2fa_token': totp.now()})
    _alpha_refused(response, 'incorrect_login')


# the shared login --------------------------------------------------------------------------------------------------

def test_a_caller_that_passes_no_code_cannot_log_a_two_factor_account_in(app, api_baseline):
    """The rule is the login's own: a caller that forgets the code is refused, never let through."""
    _person('sharedmissing')
    with app.test_request_context('/'):
        with pytest.raises(Exception, match='^missing_totp_token$'):
            log_in_with_password('sharedmissing', PASSWORD)


def test_a_wrong_code_does_not_count_as_a_successful_login(app, api_baseline, monkeypatch):
    """Only a login that passed both factors resets the onion gate and stamps activity."""
    _person_, totp = _person('sharedwrong')
    succeeded = []
    monkeypatch.setattr('app.shared.auth.onion_login_succeeded', lambda *args: succeeded.append(args))
    with app.test_request_context('/'):
        with pytest.raises(Exception, match='^incorrect_totp_token$'):
            log_in_with_password('sharedwrong', PASSWORD, _wrong(totp))
        assert succeeded == []
        assert log_in_with_password('sharedwrong', PASSWORD, totp.now()).user_name == 'sharedwrong'
    assert len(succeeded) == 1


# the limit -----------------------------------------------------------------------------------------------------------

@pytest.fixture
def limited(onion_guard_limits_limited_app, api_baseline, monkeypatch):
    monkeypatch.setitem(onion_guard_limits_limited_app.config, 'ENABLE_ALPHA_API', 'true')
    with onion_guard_limits_limited_app.app_context():
        limiter.reset()
        limiter.enabled = True
        try:
            yield onion_guard_limits_limited_app
        finally:
            limiter.reset()
            limiter.enabled = False


def test_alpha_codes_are_limited(limited):
    _person_, totp = _person('alphalimit')
    client = limited.test_client()
    answers = [_alpha(client, 'alphalimit', _wrong(totp), **AWAY) for _ in range(10)]
    assert [answer.get_json()['message'] for answer in answers] == ['incorrect_totp_token'] * 10
    last = _alpha(client, 'alphalimit', totp.now(), **AWAY)   # the right code too, once the bucket is empty
    assert last.status_code == 429 and 'jwt' not in last.get_json()


def test_a_missing_code_is_no_guess(limited):
    _person_, totp = _person('alphanoguess')
    client = limited.test_client()
    assert {_alpha(client, 'alphanoguess', **AWAY).status_code for _ in range(12)} == {400}
    assert _alpha(client, 'alphanoguess', totp.now(), **AWAY).status_code == 200
