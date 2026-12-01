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
