"""Every API password login asks an account with two-factor authentication for its code (owner ruling).

Lemmy's v3 and v4 logins asked it already (tests/test_lemmy_site.py); alpha's `/api/alpha/user/login` and the OAuth
password grant (`/api/v1/users/token`, `/oauth/token`) logged such an account in with its password alone. The rule now
lives in `app.shared.auth.log_in_with_password`, which every one of them calls, and the codes tried are counted in
one bucket per address whichever login they reach (`TOTP_SCOPE`).

Each protocol takes the code its own way and refuses in its own shape:
- alpha: the `totp_2fa_token` field, Lemmy's name; `missing_totp_token` / `incorrect_totp_token` as its message.
- OAuth: the `otp` field, or PeerTube's `X-PeerTube-OTP` header; `invalid_grant` described as `missing_totp_token` /
  `incorrect_totp_token`, and on PeerTube's endpoint PeerTube's own `missing_two_factor` (401) / `invalid_two_factor`.
"""
import time

import pyotp
import pytest

from app import db, limiter
from app.api.alpha.schema import UserCredentialsRequest, UserLoginRequest
from app.models import OAuthToken, UserTotpSecret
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
    # verify_credentials logs nobody in, but follows the login's rule on the code (owner ruling 2026-11-30)
    assert UserCredentialsRequest().fields['totp_2fa_token'].required is False
    assert UserCredentialsRequest().load({'username': 'someone', 'password': 'pw', 'totp_2fa_token': '1'})[
        'totp_2fa_token'] == '1'
    assert UserLoginRequest.__mro__[1] is UserCredentialsRequest   # still its own schema, the login's base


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


# alpha's verify_credentials --------------------------------------------------------------------------------------
# It confirmed a password without the code, so it told anyone whether a two-factor account's password was right
# (owner ruling 2026-11-30): it now asks for the code exactly as the login does.

def _verify(client, name, code=None, password=PASSWORD, **kwargs):
    body = {'username': name, 'password': password}
    if code is not None:
        body['totp_2fa_token'] = code
    return client.post('/api/alpha/user/verify_credentials', json=body, **kwargs)


@pytest.mark.parametrize('code', [None, '', '   '])
def test_verify_credentials_without_the_code_is_missing_totp_token(world, code):
    _person('verifymissing')
    _alpha_refused(_verify(world['client'], 'verifymissing', code), 'missing_totp_token')


def test_verify_credentials_with_a_wrong_code_is_incorrect_totp_token(world):
    _person_, totp = _person('verifywrong')
    _alpha_refused(_verify(world['client'], 'verifywrong', _wrong(totp)), 'incorrect_totp_token')


def test_verify_credentials_with_the_right_code_is_accepted(world):
    person, totp = _person('verifyright')
    response = _verify(world['client'], 'verifyright', f' {totp.now()} ')
    assert response.status_code == 200, response.get_data(as_text=True)
    assert 'jwt' not in (response.get_json() or {})   # still logs nobody in
    assert UserTotpSecret.query.filter_by(user_id=person.id).one().last_used_at is not None


@pytest.mark.parametrize('code', [None, '123456'])
def test_verify_credentials_without_two_factor_ignores_any_code(world, code):
    _person('verifyplain', two_factor=False)
    assert _verify(world['client'], 'verifyplain', code).status_code == 200


def test_verify_credentials_a_wrong_password_says_nothing_of_the_code(world):
    _person_, totp = _person('verifypassword')
    for code in (None, totp.now()):
        response = _verify(world['client'], 'verifypassword', code, password='wrong')
        assert response.status_code == 400 and response.get_json()['message'] not in (
            'missing_totp_token', 'incorrect_totp_token')


def test_verify_credentials_codes_draw_on_the_login_bucket(limited):
    """Six wrong codes at the login and four here use the bucket up: the right code then gets the limiter's 429."""
    _person_, totp = _person('verifylimit')
    client = limited.test_client()
    codes = [_alpha(client, 'verifylimit', _wrong(totp), **AWAY).status_code for _ in range(6)]
    codes += [_verify(client, 'verifylimit', _wrong(totp), **AWAY).status_code for _ in range(4)]
    assert codes == [400] * 10
    assert _verify(client, 'verifylimit', totp.now(), **AWAY).status_code == 429


# OAuth's password grant ----------------------------------------------------------------------------------------------

def _local(client):
    return client.get('/api/v1/oauth-clients/local').get_json()


def _grant(client, local, name, endpoint='/api/v1/users/token', headers=None, environ_base=None, **extra):
    return client.post(endpoint, data={'client_id': local['client_id'], 'client_secret': local['client_secret'],
                                       'grant_type': 'password', 'username': name, 'password': PASSWORD, **extra},
                       headers=headers or {}, environ_base=environ_base or {})


def _peertube_refused(response, code, status):
    assert response.status_code == status, response.get_data(as_text=True)
    assert response.mimetype == 'application/problem+json'
    body = response.get_json()
    assert body['code'] == code and body['status'] == status and body['type'].endswith(code)
    assert 'access_token' not in body


def _oauth_refused(response, description):
    assert response.status_code == 400, response.get_data(as_text=True)
    assert response.get_json() == {'error': 'invalid_grant', 'error_description': description}


@pytest.mark.parametrize('extra', [{}, {'otp': ''}])
def test_peertube_without_the_code_is_missing_two_factor(world, extra):
    person, _totp = _person('ptmissing')
    _peertube_refused(_grant(world['client'], _local(world['client']), 'ptmissing', **extra), 'missing_two_factor', 401)
    assert OAuthToken.query.filter_by(user_id=person.id).count() == 0


def test_peertube_with_a_wrong_code_is_invalid_two_factor(world):
    person, totp = _person('ptwrong')
    _peertube_refused(_grant(world['client'], _local(world['client']), 'ptwrong', otp=_wrong(totp)),
                      'invalid_two_factor', 400)
    _peertube_refused(_grant(world['client'], _local(world['client']), 'ptwrong',
                             headers={'X-PeerTube-OTP': _wrong(totp)}), 'invalid_two_factor', 400)
    assert OAuthToken.query.filter_by(user_id=person.id).count() == 0


@pytest.mark.parametrize('how', ['field', 'header'])
def test_peertube_with_the_right_code_logs_in(world, how):
    person, totp = _person(f'ptright{how}')
    local = _local(world['client'])
    if how == 'field':
        response = _grant(world['client'], local, person.user_name, otp=totp.now())
    else:   # PeerTube's own apps send it in a header (x-peertube-otp)
        response = _grant(world['client'], local, person.user_name, headers={'X-PeerTube-OTP': totp.now()})
    assert response.status_code == 200, response.get_data(as_text=True)
    assert OAuthToken.query.filter_by(user_id=person.id).count() == 1


@pytest.mark.parametrize('extra', [{}, {'otp': '123456'}])
def test_peertube_without_two_factor_ignores_any_code(world, extra):
    _person('ptplain', two_factor=False)
    assert _grant(world['client'], _local(world['client']), 'ptplain', **extra).status_code == 200


def test_oauth_token_without_the_code_is_missing_totp_token(world):
    _person('oamissing')
    _oauth_refused(_grant(world['client'], _local(world['client']), 'oamissing', endpoint='/oauth/token'),
                   'missing_totp_token')


def test_oauth_token_with_a_wrong_code_is_incorrect_totp_token(world):
    _person_, totp = _person('oawrong')
    _oauth_refused(_grant(world['client'], _local(world['client']), 'oawrong', endpoint='/oauth/token',
                          otp=_wrong(totp)), 'incorrect_totp_token')


def test_oauth_token_with_the_right_code_logs_in(world):
    _person_, totp = _person('oaright')
    response = _grant(world['client'], _local(world['client']), 'oaright', endpoint='/oauth/token', otp=totp.now())
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.get_json()['access_token']


def test_oauth_token_without_two_factor_logs_in(world):
    _person('oaplain', two_factor=False)
    assert _grant(world['client'], _local(world['client']), 'oaplain', endpoint='/oauth/token').status_code == 200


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


def test_peertube_codes_are_limited(limited):
    _person_, totp = _person('ptlimit')
    client = limited.test_client()
    local = _local(client)
    codes = [_grant(client, local, 'ptlimit', otp=_wrong(totp), environ_base=AWAY['environ_base']).status_code
             for _ in range(10)]
    assert codes == [400] * 10
    last = _grant(client, local, 'ptlimit', otp=totp.now(), environ_base=AWAY['environ_base'])
    _peertube_refused(last, 'too_many_requests', 429)


def test_a_missing_code_is_no_guess(limited):
    _person_, totp = _person('alphanoguess')
    client = limited.test_client()
    assert {_alpha(client, 'alphanoguess', **AWAY).status_code for _ in range(12)} == {400}
    assert _alpha(client, 'alphanoguess', totp.now(), **AWAY).status_code == 200


def test_every_api_login_draws_on_one_bucket_of_codes(limited):
    """Codes spread over alpha, the OAuth grant and Lemmy's login are counted together: a bucket per API would give an
    address a guessing oracle per API."""
    _person_, totp = _person('sharedlimit')
    client = limited.test_client()
    local = _local(client)
    codes = [_alpha(client, 'sharedlimit', _wrong(totp), **AWAY).status_code for _ in range(4)]
    codes += [_grant(client, local, 'sharedlimit', otp=_wrong(totp), environ_base=AWAY['environ_base']).status_code
              for _ in range(3)]
    codes += [client.post('/api/v3/user/login', json={'username_or_email': 'sharedlimit', 'password': PASSWORD,
                                                      'totp_2fa_token': _wrong(totp)}, **AWAY).status_code
              for _ in range(3)]
    assert codes == [400] * 10
    last = client.post('/api/v3/user/login', json={'username_or_email': 'sharedlimit', 'password': PASSWORD,
                                                   'totp_2fa_token': totp.now()}, **AWAY)
    assert last.status_code == 429 and last.get_json() == {'error': 'rate_limit_error'}
