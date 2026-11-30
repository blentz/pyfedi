"""The password from Pixelfed's app (O5, spec 2026-11-30-peertube-pixelfed-completion §4.3): its change-password
screen (current_password, new_password, confirm_password) through app.shared.account, as Lemmy's and PeerTube's, with
the security scope the official app asks for. Every token ends with the old password, as on the web."""
import pytest

from app import db
from app.models import User
from app.oauth_server import tokens
from tests.test_pixelfed_more import _call, world  # noqa: F401  the fixture

PASSWORD = 'the-current-password'


@pytest.fixture
def me(world):  # noqa: F811
    world['me'].set_password(PASSWORD, revoke_sessions=False)
    db.session.commit()
    return world


@pytest.mark.parametrize('path', ['/api/v1.1/accounts/change-password', '/api/pixelfed/v1/accounts/change-password'])
def test_the_password_is_changed_after_the_current_one(me, path):
    response = _call(me, 'post', path, json={'current_password': PASSWORD, 'new_password': 'a-new-password',
                                             'confirm_password': 'a-new-password'})
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.get_json()['id'] == str(me['me'].id)
    db.session.expire_all()
    assert db.session.get(User, me['me'].id).check_password('a-new-password')


@pytest.mark.parametrize('body', [
    {'new_password': 'a-new-password', 'confirm_password': 'a-new-password'},
    {'current_password': 'wrong', 'new_password': 'a-new-password', 'confirm_password': 'a-new-password'},
    {'current_password': PASSWORD, 'new_password': 'a-new-password', 'confirm_password': 'another-password'},
    {'current_password': PASSWORD, 'new_password': 'short', 'confirm_password': 'short'},
])
def test_a_change_is_refused_as_pixelfed_refuses_it(me, body):
    response = _call(me, 'post', '/api/v1.1/accounts/change-password', json=body)
    assert response.status_code == 422 and response.get_json()['error']
    db.session.expire_all()
    assert db.session.get(User, me['me'].id).check_password(PASSWORD)


def test_a_token_without_the_security_scope_is_refused(me):
    access, _refresh = tokens.issue_token(me['app'], me['me'], 'read write')
    response = _call(me, 'post', '/api/v1.1/accounts/change-password', headers={'Authorization': f'Bearer {access}'},
                     json={'current_password': PASSWORD, 'new_password': 'a-new-password',
                           'confirm_password': 'a-new-password'})
    assert response.status_code == 403
