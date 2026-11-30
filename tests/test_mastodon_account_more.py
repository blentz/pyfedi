"""A person's own account from a Mastodon app beyond update_credentials: signing up (the web form's rules), the emailed
check sent again, the profile (4.5's), avatar and banner removal, notes on others, OpenID Connect's userinfo, and the
account features PieFed has no form of (featuring accounts, removing a follower), refused."""
from unittest.mock import patch

import pytest

from app import db
from app.models import File, Post, User, UserNote
from app.oauth_server import tokens
from app.utils import set_setting
from tests.factories import make_community, make_post, make_user

PASSWORD = 'correct horse battery'


@pytest.fixture
def world(app, api_baseline):
    registered, _secret = tokens.register_app('Tusky', ['https://app.example/cb'], 'read write follow profile', None)
    me = make_user(None, 'ownme', local=True)
    other = make_user(None, 'ownother', local=True)
    access, _refresh = tokens.issue_token(registered, me, 'read write follow profile')
    reader, _refresh = tokens.issue_token(registered, me, 'read')
    app_token, _none = tokens.issue_token(registered, None, 'read write', with_refresh=False)
    return {'me': me, 'other': other, 'app': registered, 'token': access, 'reader': reader, 'app_token': app_token,
            'site': api_baseline.site, 'client': app.test_client()}


def _call(world, method, path, token=None, **kwargs):
    headers = {'Authorization': f"Bearer {token or world['token']}"} if token is not False else {}
    return getattr(world['client'], method)(path, headers=headers, **kwargs)


def _ok(response):
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def _open(world, verification=False, private=False):
    site = world['site']
    site.registration_mode, site.application_question, site.private_instance, site.tos_url = 'Open', '', private, None
    db.session.commit()
    set_setting('captcha_enabled', False)
    set_setting('email_verification', verification)


def _sign_up(world, name, **extra):
    fields = {'username': name, 'email': f'{name}@example.com', 'password': PASSWORD, 'agreement': True, **extra}
    with patch('app.auth.util.finalize_user_setup'), patch('app.auth.util.sync_user_with_ldap'), \
            patch('app.auth.util.handle_abandoned_open_instance'), patch('app.auth.util.send_email_verification'):
        return _call(world, 'post', '/api/v1/accounts', token=world['app_token'], json=fields)


def test_signing_up_answers_a_token_for_the_new_account(world):
    _open(world)
    token = _ok(_sign_up(world, 'mastosignup'))
    assert token['token_type'] == 'Bearer' and token['scope'] == 'read write' and token['created_at'] > 0
    person = User.query.filter_by(user_name='mastosignup').one()
    me = _ok(_call(world, 'get', '/api/v1/accounts/verify_credentials', token=token['access_token']))
    assert me['id'] == str(person.id)


def test_signing_up_is_open_on_a_private_instance_as_the_web_form_is(world):
    _open(world, private=True)
    assert _sign_up(world, 'privatesignup').status_code == 200
    assert _call(world, 'post', '/api/v1/accounts', token=False, json={}).status_code == 401


def test_a_sign_up_is_refused_by_the_web_forms_rules(world):
    _open(world)
    refused = _sign_up(world, 'noagreement', agreement=False)
    assert refused.status_code == 422 and 'Agreement' in refused.get_json()['error']
    short = _sign_up(world, 'shortpassword', password='x')
    assert short.status_code == 422
    assert _sign_up(world, 'notext', username=7).status_code == 422
    person = _call(world, 'post', '/api/v1/accounts', json={'username': 'signedin', 'agreement': True})
    assert person.status_code == 403
    world['site'].registration_mode = 'Closed'
    db.session.commit()
    assert _sign_up(world, 'closedsignup').get_json()['error'] == 'registration_closed'
    assert User.query.filter(User.user_name.in_(['noagreement', 'shortpassword', 'closedsignup'])).count() == 0


def test_an_unchecked_account_has_its_check_sent_again_and_nothing_else(world):
    _open(world, verification=True)
    token = _ok(_sign_up(world, 'unchecked'))['access_token']
    person = User.query.filter_by(user_name='unchecked').one()
    assert person.verified is False
    assert _call(world, 'get', '/api/v1/accounts/verify_credentials', token=token).status_code == 401
    with patch('app.auth.util.send_email_verification') as sent:
        assert _ok(_call(world, 'post', '/api/v1/emails/confirmations', token=token)) == {}
        assert _ok(_call(world, 'post', '/api/v1/emails/confirmations', token=token,
                         json={'email': 'UNCHECKED@example.com'})) == {}
    assert sent.call_count == 2 and sent.call_args.args[0].id == person.id
    changed = _call(world, 'post', '/api/v1/emails/confirmations', token=token, json={'email': 'new@example.com'})
    assert changed.status_code == 422
    with patch('app.auth.util.send_email_verification', side_effect=Exception('smtp is down')):
        assert _call(world, 'post', '/api/v1/emails/confirmations', token=token).status_code == 503
    reader, _none = tokens.issue_token(world['app'], person, 'read', with_refresh=False)
    assert _call(world, 'post', '/api/v1/emails/confirmations', token=reader).status_code == 403


@pytest.mark.parametrize('who', ['nobody', 'unknown', 'app', 'checked', 'banned', 'pending'])
def test_the_check_is_sent_again_only_for_an_unchecked_account(world, who):
    person = make_user(None, 'confirmwho', local=True)
    person.verified = who == 'checked'
    person.banned = who == 'banned'
    if who == 'pending':
        person.registration_pending_since = person.created
    db.session.commit()
    given = {'nobody': False, 'unknown': 'not-a-token', 'app': world['app_token']}
    token = given[who] if who in given else tokens.issue_token(world['app'], person, 'write', with_refresh=False)[0]
    response = _call(world, 'post', '/api/v1/emails/confirmations', token=token)
    assert response.status_code == (403 if who in ('checked', 'pending') else 401)


def test_the_profile_is_read_and_edited(world):
    me = world['me']
    me.title, me.about, me.ap_manually_approves_followers = 'Own Me', 'about me', False
    db.session.commit()
    profile = _ok(_call(world, 'get', '/api/v1/profile', token=world['reader']))
    assert profile['id'] == str(me.id) and profile['display_name'] == 'Own Me' and profile['note'] == 'about me'
    assert profile['locked'] is False and profile['show_media'] is True and profile['attribution_domains'] == []
    edited = _ok(_call(world, 'patch', '/api/v1/profile', json={'display_name': 'Renamed', 'locked': True,
                                                               'show_media': True, 'avatar_description': ''}))
    assert edited['display_name'] == 'Renamed' and edited['locked'] is True
    assert _call(world, 'patch', '/api/v1/profile', token=world['reader'], json={}).status_code == 403


@pytest.mark.parametrize('fields', [{'show_media': False}, {'show_featured': 'false'}, {'avatar_description': 'me'},
                                    {'attribution_domains': ['example.com']}, {'display_name': 'x' * 300}])
def test_what_a_piefed_profile_cannot_be_is_refused_before_anything_changes(world, fields):
    response = _call(world, 'patch', '/api/v1/profile', json={'note': 'changed', **fields})
    assert response.status_code == 422
    db.session.refresh(world['me'])
    assert world['me'].about != 'changed'


def test_a_profile_edit_that_is_no_object_is_refused(world):
    assert _call(world, 'patch', '/api/v1/profile', json=['x']).status_code == 422


@pytest.mark.parametrize('which, column', [('avatar', 'avatar_id'), ('header', 'cover_id')])
def test_the_avatar_and_banner_are_removed(world, which, column):
    file = File(file_path='app/static/media/users/xx/nothere.png')
    db.session.add(file)
    db.session.commit()
    setattr(world['me'], column, file.id)
    db.session.commit()
    profile = _ok(_call(world, 'delete', f'/api/v1/profile/{which}'))
    assert profile[which].endswith('/static/images/1px.gif')
    db.session.refresh(world['me'])
    assert getattr(world['me'], column) is None and db.session.get(File, file.id) is None
    assert _ok(_call(world, 'delete', f'/api/v1/profile/{which}'))   # none left: nothing to do


def test_update_credentials_takes_locked(world):
    """It was left out: an app's "approve followers" switch changed nothing."""
    response = _ok(_call(world, 'patch', '/api/v1/accounts/update_credentials', json={'locked': True}))
    assert response['locked'] is True
    db.session.refresh(world['me'])
    assert world['me'].ap_manually_approves_followers is True


def test_update_credentials_carries_indexable_to_the_posts(world):
    """As the settings page does: each post keeps its own copy, which stayed as it was."""
    post = make_post(make_community('indexing'), world['me'], ap_id='https://test.piefed.local/post/idx1')
    post.indexable = True
    world['me'].indexable = True
    db.session.commit()
    _ok(_call(world, 'patch', '/api/v1/accounts/update_credentials', json={'indexable': False}))
    db.session.expire_all()
    assert db.session.get(Post, post.id).indexable is False


def test_a_note_on_an_account(world):
    other = world['other']
    relation = _ok(_call(world, 'post', f'/api/v1/accounts/{other.id}/note', json={'comment': '  met them  '}))
    assert relation['note'] == 'met them' and relation['id'] == str(other.id)
    assert _ok(_call(world, 'post', f'/api/v1/accounts/{other.id}/note', data={'comment': ''}))['note'] == ''
    assert UserNote.query.filter_by(user_id=world['me'].id, target_id=other.id).count() == 1
    assert _call(world, 'post', f'/api/v1/accounts/{other.id}/note', json={'comment': 'x' * 2001}).status_code == 422
    assert _call(world, 'post', f'/api/v1/accounts/{other.id}/note', json={'comment': 5}).status_code == 422
    assert _call(world, 'post', '/api/v1/accounts/99999999/note', json={'comment': 'x'}).status_code == 404


@pytest.mark.parametrize('action', ['endorse', 'pin', 'remove_from_followers'])
def test_featuring_an_account_and_removing_a_follower_are_refused(world, action):
    response = _call(world, 'post', f'/api/v1/accounts/{world["other"].id}/{action}')
    assert response.status_code == 422 and response.get_json()['error'].startswith('Validation failed')
    assert _call(world, 'post', f'/api/v1/accounts/99999999/{action}').status_code == 404


@pytest.mark.parametrize('action', ['unendorse', 'unpin'])
def test_unfeaturing_answers_the_relationship_as_it_is(world, action):
    relation = _ok(_call(world, 'post', f'/api/v1/accounts/{world["other"].id}/{action}'))
    assert relation['endorsed'] is False
    assert _call(world, 'post', f'/api/v1/accounts/99999999/{action}').status_code == 404


def test_nobody_is_featured_and_no_list_holds_an_account(world):
    other = world['other']
    assert _ok(_call(world, 'get', '/api/v1/endorsements')) == []
    assert _ok(_call(world, 'get', f'/api/v1/accounts/{other.id}/endorsements')) == []
    assert _ok(_call(world, 'get', f'/api/v1/accounts/{other.id}/lists')) == []
    for path in ('/api/v1/accounts/99999999/endorsements', '/api/v1/accounts/99999999/lists'):
        assert _call(world, 'get', path).status_code == 404


def test_userinfo_is_openid_connects_claims(world):
    info = _ok(_call(world, 'get', '/oauth/userinfo'))
    assert info['preferred_username'] == 'ownme' and info['sub'] == world['me'].profile_id()
    assert info['iss'].endswith('/') and info['picture'].startswith('http')
    assert _call(world, 'get', '/oauth/userinfo', token=world['reader']).status_code == 403
