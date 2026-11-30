"""A password login for an account that has not finished joining (spec 2026-11-30-lemmy-v4-design §6, §10): one whose
application waits for an admin, or whose address is not checked yet, gets no token from Lemmy's or alpha's login, as
the web's login sends each to its own page instead of logging it in. The finding: both logins handed out a token, and
the one for an account whose application waits acted for it. It predates the v4 branch."""
import pytest

from app import cache, db
from app.models import UserRegistration
from tests.factories import make_user

PASSWORD = 'a-good-password'


@pytest.fixture
def world(app, api_baseline, monkeypatch):
    monkeypatch.setitem(app.config, 'ENABLE_ALPHA_API', 'true')
    cache.clear()
    person = make_user(None, 'joining', local=True)
    person.set_password(PASSWORD)
    db.session.commit()
    return {'person': person, 'client': app.test_client()}


def _lemmy(world):
    return world['client'].post('/api/v3/user/login', json={'username_or_email': 'joining', 'password': PASSWORD})


def _alpha(world):
    return world['client'].post('/api/alpha/user/login', json={'username': 'joining', 'password': PASSWORD})


def test_a_member_who_has_finished_joining_logs_in(world):
    assert _lemmy(world).status_code == 200 and _lemmy(world).get_json()['jwt']
    assert _alpha(world).status_code == 200 and _alpha(world).get_json()['jwt']


def test_an_application_waiting_for_an_admin_gets_no_token(world):
    db.session.add(UserRegistration(user_id=world['person'].id, status=0))
    db.session.commit()
    for response in (_lemmy(world), _alpha(world)):
        assert response.status_code == 400, response.get_data(as_text=True)
        assert 'jwt' not in response.get_json()
    assert _lemmy(world).get_json() == {'error': 'registration_application_is_pending'}


def test_an_address_not_checked_yet_gets_no_token(world):
    world['person'].verified = False
    db.session.commit()
    for response in (_lemmy(world), _alpha(world)):
        assert response.status_code == 400, response.get_data(as_text=True)
        assert 'jwt' not in response.get_json()
    assert _lemmy(world).get_json() == {'error': 'email_not_verified'}


def test_a_wrong_password_says_nothing_of_the_account_joining(world):
    world['person'].verified = False
    db.session.commit()
    response = world['client'].post('/api/v3/user/login', json={'username_or_email': 'joining', 'password': 'wrong'})
    assert response.get_json() == {'error': 'incorrect_login'}
