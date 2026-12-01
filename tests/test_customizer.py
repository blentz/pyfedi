"""Customizer support (modern UI plan P6): the setting, the scopes, the links; the token set API; the preview."""
from unittest.mock import patch

import pytest
from bs4 import BeautifulSoup

from app import db
from app.oauth_scopes import covers, parse_scope
from app.tokens.customizer import customize_link, customizer_origin, origin_of
from app.utils import set_setting
from tests import test_token_sets
from tests.test_profile_customization import signed_in

pytestmark = pytest.mark.usefixtures('site')


@pytest.fixture
def world(app, db_session):
    return test_token_sets.world.__wrapped__(app, db_session)


def page(response):
    return BeautifulSoup(response.get_data(as_text=True), 'html.parser')


class TestTheSetting:
    @pytest.mark.parametrize('value, origin', [
        ('https://customizer.example', 'https://customizer.example'),
        ('https://Customizer.Example/', 'https://customizer.example'),
        ('https://customizer.example:8443', 'https://customizer.example:8443'),
        ('http://customizer.example', None), ('https://customizer.example/app', None),
        ('https://customizer.example/?x=1', None), ('https://customizer.example/#x', None),
        ('https://u:p@customizer.example', None), ('https://', None), ('https://customizer.example:99999', None),
        ("https://a.example 'unsafe-inline'", None), ('https://a.example;b', None), ('https://bü.example', None),
        ('', None), (None, None), (3, None), ('javascript:alert(1)', None),
    ])
    def test_only_an_https_origin(self, value, origin):
        assert origin_of(value) == origin

    def test_read_back_checked_and_the_link(self, app, world):
        with app.test_request_context('/'):
            assert customizer_origin() is None and customize_link('community', 3) is None
            set_setting('customizer_url', 'https://customizer.example')
            link = customize_link('community', 3)
            assert link.startswith('https://customizer.example/?site=') and link.endswith('&kind=community&owner=3')
            set_setting('customizer_url', 'http://stored.otherwise.example')
            assert customize_link('community', 3) is None

    def test_the_admin_form(self, app, db_session):
        from app.utils import get_setting
        from tests.test_media_cap import _misc_client
        client = _misc_client(app)
        with patch('app.admin.routes.render_template', return_value='rendered') as render:
            client.post('/admin/misc', data=dict(client.misc_payload, customizer_url='https://Customizer.example/'))
        assert get_setting('customizer_url', '') == 'https://customizer.example'
        with patch('app.admin.routes.render_template', return_value='rendered') as render:
            client.post('/admin/misc', data=dict(client.misc_payload, customizer_url='http://nope.example/x'))
        assert 'customizer_url' in render.call_args.kwargs['form'].errors
        assert get_setting('customizer_url', '') == 'https://customizer.example'
        with patch('app.admin.routes.render_template', return_value='rendered') as render:
            client.get('/admin/misc')
        assert render.call_args.kwargs['form'].customizer_url.data == 'https://customizer.example'


class TestTheScopes:
    def test_tokens_stand_apart_from_read_and_write(self):
        assert parse_scope('tokens') == 'tokens' and parse_scope('tokens:read tokens:write')
        assert covers('tokens', 'tokens:read') and covers('tokens', 'tokens:write')
        assert not covers('read write follow', 'tokens:read') and not covers('read write', 'tokens:write')
        assert not covers('tokens:read', 'tokens:write')

    def test_the_consent_page_describes_them(self):
        from app.oauth_server.routes import SCOPE_LABELS
        assert {'tokens', 'tokens:read', 'tokens:write'} <= set(SCOPE_LABELS)


def test_the_links_show_only_with_a_customizer(app, world):
    from tests.test_modern_ui import configure
    configure(default_ui='modern')
    client, _token = signed_in(app, world['mod'])
    cid = world['community'].id
    for url in (f'/community/{cid}/appearance', f'/community/{cid}/appearance/theme'):
        assert page(client.get(url)).find(id='customize-link') is None
    set_setting('customizer_url', 'https://customizer.example')
    for url in (f'/community/{cid}/appearance', f'/community/{cid}/appearance/theme'):
        assert page(client.get(url)).find(id='customize-link')['href'].startswith('https://customizer.example/?site=')


# --- the token set API (task 2)

def bearer(app, user, scope='tokens'):
    from app.oauth_server import tokens
    with app.test_request_context('/'):
        registered, _secret = tokens.register_app('Customizer', ['urn:ietf:wg:oauth:2.0:oob'], scope, None)
        access, _refresh = tokens.issue_token(registered, user, scope)
    return {'Authorization': f'Bearer {access}'}


def api(app, method, path, user, scope='tokens', **kwargs):
    from tests.conftest import forget_login
    forget_login()
    return getattr(app.test_client(), method)(f'/api/tokens/v1{path}', headers=bearer(app, user, scope), **kwargs)


class TestTheAPI:
    def test_the_owners_a_person_may_edit(self, app, world):
        owners = api(app, 'get', '/owners', world['mod']).get_json()
        assert [(owner['kind'], owner['owner']) for owner in owners] == [
            ('profile', world['mod'].id), ('user', world['mod'].id), ('community', world['community'].id)]
        admin = db.session.get(type(world['mod']), 1)
        kinds = [owner['kind'] for owner in api(app, 'get', '/owners', admin).get_json()]
        assert kinds[-1] == 'domain'

    def test_scopes(self, app, world):
        path = f"/sets/community/{world['community'].id}"
        assert api(app, 'get', path, world['mod'], scope='read write').status_code == 403
        assert api(app, 'get', path, world['mod'], scope='tokens:read').status_code == 200
        assert api(app, 'put', path + '/draft', world['mod'], scope='tokens:read', json={}).status_code == 403
        assert app.test_client().get(f'/api/tokens/v1{path}').status_code == 401

    def test_others_sets_are_not_found(self, app, world):
        member = world['member']
        for path in (f"/sets/community/{world['community'].id}", f"/sets/user/{world['mod'].id}", '/sets/team/1',
                     '/sets/community/99999999999', '/sets/domain/1'):
            assert api(app, 'get', path, member).status_code == 404, path

    def test_draft_check_publish_rollback_remove(self, app, world):
        from tests.test_modern_ui_tokens import default_data
        from tests.test_token_sets import failing_contrast
        mod, path = world['mod'], f"/sets/community/{world['community'].id}"
        empty = api(app, 'get', path, mod).get_json()
        assert empty['published'] is None and empty['draft'] is None and empty['history'] == []
        saved = api(app, 'put', path + '/draft', mod, json=failing_contrast())
        assert saved.status_code == 200 and saved.get_json()['draft'] and saved.get_json()['draft_updated_at']
        assert api(app, 'put', path + '/draft', mod, json={'colour': 1}).get_json() == {
            'failures': ['colour: unknown group']}
        checked = api(app, 'post', path + '/check', mod, json=failing_contrast()).get_json()['failures']
        assert checked and all('needs 4.5:1' in failure for failure in checked)
        assert api(app, 'post', path + '/check', mod, json=default_data()).get_json() == {'failures': []}
        refused = api(app, 'post', path + '/publish', mod)
        assert refused.status_code == 422 and refused.get_json()['failures'] == checked
        assert api(app, 'post', path + '/publish', mod, json=default_data()).get_json()['version'] == 1
        published = api(app, 'post', path + '/publish', mod, json={}).get_json()
        assert published['version'] == 2 and [kept['version'] for kept in published['history']] == [2, 1]
        restored = api(app, 'post', path + '/rollback', mod, json={'version': 1}).get_json()
        assert restored['version'] == 3 and restored['published'] == default_data()
        for bad in ({'version': 'one'}, {'version': True}, {'version': 0}, [], {'version': 2 ** 40}):
            assert api(app, 'post', path + '/rollback', mod, json=bad).get_json() == {
                'failures': ['version must be a version number']}
        assert api(app, 'post', path + '/rollback', mod, json={'version': 77}).get_json() == {
            'failures': ['there is no such version']}
        assert api(app, 'delete', path + '/draft', mod).get_json()['draft'] is None
        assert api(app, 'delete', path, mod).get_json()['published'] is None

    def test_bodies_that_are_not_sets(self, app, world):
        mod, path = world['mod'], f"/sets/user/{world['mod'].id}"
        from app.tokens.validate import MAX_BYTES
        assert api(app, 'put', path + '/draft', mod, data=b'{').get_json() == {'failures': ['not JSON']}
        big = api(app, 'put', path + '/draft', mod, data=b' ' * (MAX_BYTES + 1))
        assert big.status_code == 422 and big.get_json()['failures'][0].startswith('a token set is at most')
        assert api(app, 'post', path + '/check', mod, data=b'[').status_code == 422
        assert api(app, 'post', path + '/publish', mod, data=b'nope').status_code == 422
        assert api(app, 'post', path + '/rollback', mod, data=b'nope').status_code == 422
        assert api(app, 'put', path + '/draft', mod).get_json() == {'failures': ['the set must be a JSON object']}
