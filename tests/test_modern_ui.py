"""Modern UI P0 (spec docs/superpowers/specs/2026-11-29-modern-ui-design.md; plan 2026-11-30-modern-ui-p0.md): which
UI a request gets, the template step and the compatibility shell, the chrome, switching, and the settings pages.

The classic UI is the default everywhere and must not change: the golden page tests guard that; here, a page with
the modern UI off is checked to carry none of the modern markup.
"""
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from app import db, ui
from app.models import User, first_config
from app.storefront import clear_domain_cache
from tests.conftest import forget_login
from tests.factories import grant_permission, make_instance, make_user
from tests.test_admin_site_profile import csrf, login

pytestmark = pytest.mark.usefixtures('site')

REPO = Path(__file__).resolve().parent.parent
CONTACT = 'admin@example.com'   # the first domain's page needs one to save
HOST = 'test.piefed.local'   # the test config's SERVER_NAME: where the client sends cookies


@pytest.fixture
def people(app, db_session):
    """User 1 (who passes every permission check), a member, and a domain admin who is not user 1."""
    instance = make_instance('test.piefed.local', software='piefed')
    founder = make_user(instance, 'founder', local=True)
    member = make_user(instance, 'member', local=True)
    admin = make_user(instance, 'domainadmin', local=True)
    for user in (founder, member, admin):
        user.verified = True
    db.session.commit()
    grant_permission(admin, 'change instance settings')
    yield {'member': member, 'admin': admin}
    clear_domain_cache()


def configure(**values):
    row = first_config()
    for name, value in values.items():
        setattr(row, name, value)
    db.session.commit()
    clear_domain_cache()


def client_for(app, user=None):
    forget_login()
    client = app.test_client()
    if user is not None:
        login(client, user)
    return client


def page(client, path='/keyboard_shortcuts'):
    forget_login()
    response = client.get(path)
    assert response.status_code == 200, response.status_code
    return BeautifulSoup(response.get_data(as_text=True), 'html.parser')


def is_modern(soup) -> bool:
    return 'm-ui' in (soup.html.get('class') or [])


# --- which UI a request gets (§3.1) ---

class TestResolving:
    def test_classic_is_the_default(self, app, people):
        assert not is_modern(page(client_for(app)))
        assert not is_modern(page(client_for(app, people['member'])))

    def test_the_domain_default_reaches_visitors_and_undecided_members(self, app, people):
        configure(default_ui='modern')
        assert is_modern(page(client_for(app)))
        assert is_modern(page(client_for(app, people['member'])))

    def test_an_unknown_domain_default_is_classic(self, app, people):
        configure(default_ui='fancy')
        assert not is_modern(page(client_for(app)))

    def test_a_member_choice_counts_only_while_modern_is_offered(self, app, people):
        member = people['member']
        member.ui = 'modern'
        db.session.commit()
        assert not is_modern(page(client_for(app, member)))
        configure(offer_modern_ui=True)
        assert is_modern(page(client_for(app, member)))

    def test_a_member_can_keep_classic_on_a_modern_domain(self, app, people):
        configure(default_ui='modern')
        people['member'].ui = 'classic'
        db.session.commit()
        assert not is_modern(page(client_for(app, people['member'])))

    def test_a_stored_value_that_is_not_a_ui_is_passed_over(self, app, people):
        configure(offer_modern_ui=True)
        people['member'].ui = 'evil'
        db.session.commit()
        assert not is_modern(page(client_for(app, people['member'])))

    def test_a_domain_manager_may_try_modern_before_it_is_offered(self, app, people):
        admin = people['admin']
        admin.ui = 'modern'
        db.session.commit()
        assert is_modern(page(client_for(app, admin)))
        forget_login()
        with app.test_request_context():
            assert ui.modern_offered() is False   # a visitor is not offered it

    @pytest.mark.parametrize('value, expected', [('classic', False), ('modern', True), ('nonsense', False),
                                                 ('modern ', False), ('', False)])
    def test_the_session_override_is_checked(self, app, people, value, expected):
        configure(offer_modern_ui=True)
        client = client_for(app)
        client.set_cookie(ui.COOKIE, value, domain=HOST)
        assert is_modern(page(client)) is expected

    def test_a_session_override_of_modern_needs_the_offer(self, app, people):
        client = client_for(app)
        client.set_cookie(ui.COOKIE, 'modern', domain=HOST)
        assert not is_modern(page(client))

    def test_the_override_beats_the_members_choice(self, app, people):
        configure(offer_modern_ui=True)
        people['member'].ui = 'modern'
        db.session.commit()
        client = client_for(app, people['member'])
        client.set_cookie(ui.COOKIE, 'classic', domain=HOST)
        assert not is_modern(page(client))

    def test_it_is_worked_out_once_per_request(self, app, people, monkeypatch):
        calls = []
        real = ui.resolve
        monkeypatch.setattr(ui, 'resolve', lambda: calls.append(1) or real())
        with app.test_request_context():
            assert ui.current_ui() == ui.current_ui() == ui.CLASSIC
        assert calls == [1]

    def test_outside_a_request_it_is_classic(self, app):
        assert ui.current_ui() == ui.CLASSIC and not ui.rendering_modern()

    def test_a_sister_domain_inherits_the_first_domains_default(self, app, admin_domain_branding_domains):
        from app.domain_config import effective
        configure(default_ui='modern', offer_modern_ui=True)
        shop = admin_domain_branding_domains['shop']
        assert ui.domain_default(shop) == ui.MODERN
        with app.test_request_context():
            assert ui.modern_offered(shop)
        shop_row = db.session.get(__import__('app.models', fromlist=['SiteDomain']).SiteDomain, shop.id).config()
        shop_row.default_ui = 'classic'
        db.session.commit()
        clear_domain_cache()
        assert ui.domain_default(shop) == ui.CLASSIC and effective(shop)['offer_modern_ui'] is True

    def test_non_page_responses_never_ask(self, app, people, monkeypatch):
        """Federation, the APIs, feeds and static files: only app.utils.render_template asks."""
        configure(default_ui='modern')
        asked = []
        monkeypatch.setattr(ui, 'resolve', lambda: asked.append(1) or ui.MODERN)
        client = client_for(app)
        for path in ('/.well-known/nodeinfo', '/nodeinfo/2.0', '/api/v3/site', '/static/js/htmx.min.js',
                     '/tokens/schema/v1.json', '/manifest.json'):
            forget_login()
            client.get(path)
        assert asked == []
        page(client)
        assert asked == [1]


# --- the template step and the shell (§3.2, MU11, MU20) ---

class TestRendering:
    def test_a_classic_page_renders_in_the_shell(self, app, people):
        configure(default_ui='modern')
        soup = page(client_for(app, people['member']))
        main = soup.find('main', id='m-main')
        assert 'm-compat' in main['class']
        assert main.find(id='outer_container').find(string=re.compile('Keyboard shortcuts', re.I))
        assert soup.find('nav', class_='m-rail') and soup.find('nav', class_='m-modes')
        assert not soup.find(id='navbarSupportedContent')   # classic chrome is gone
        hrefs = [link['href'] for link in soup.find_all('link', rel='stylesheet')]
        assert hrefs[0].startswith('/static/css/modern/modern.css')   # it fixes the layer order, so first
        assert any('classic-compat.css' in href for href in hrefs)
        scripts = [script.get('src', '') for script in soup.find_all('script')]
        assert any('bootstrap' in src for src in scripts) and any('js/scripts.js' in src for src in scripts)

    def test_every_script_carries_the_nonce(self, app, people):
        configure(default_ui='modern')
        client = client_for(app, people['member'])
        forget_login()
        response = client.get('/keyboard_shortcuts')
        soup = BeautifulSoup(response.get_data(as_text=True), 'html.parser')
        nonce = re.search(r"'nonce-([^']+)'", response.headers['Content-Security-Policy']).group(1)
        executable = [s for s in soup.find_all('script') if s.get('type') not in ('speculationrules',)]
        assert executable and all(s.get('nonce') == nonce for s in executable)

    def test_the_shell_keeps_what_classic_pages_rely_on(self, app, people):
        configure(default_ui='modern')
        soup = page(client_for(app, people['member']))
        assert soup.find('meta', attrs={'name': 'csrf-token'})['content']
        assert 'x-csrftoken' in soup.body['hx-headers']
        for needed in ('voting_dialog', 'reaction_dialog', 'alt_text_words', 'sr_status', 'loading_animation'):
            assert soup.find(id=needed), needed
        assert soup.find('a', class_='m-skip')['href'] == '#m-main'

    def test_a_ported_page_renders_its_modern_template(self, app, people, monkeypatch):
        configure(default_ui='modern')
        monkeypatch.setattr(ui, 'has_modern', lambda name: name == 'keyboard_shortcuts.html')
        rendered = []
        monkeypatch.setattr(ui.flask, 'render_template', lambda name, **context: rendered.append(name) or 'ported')
        forget_login()
        assert client_for(app).get('/keyboard_shortcuts').get_data(as_text=True) == 'ported'
        assert rendered == ['ui/modern/keyboard_shortcuts.html']

    def test_has_modern_looks_in_the_modern_tree(self):
        assert ui.has_modern('compat_base.html') and not ui.has_modern('index.html')

    def test_modern_names_resolve(self):
        assert ui.modern_name('base.html', 'index.html') == ui.SHELL
        assert ui.modern_name('themes/dillo/base.html', 'index.html') == ui.SHELL
        assert ui.modern_name('_side_pane.html', 'index.html') == '_side_pane.html'
        assert ui.modern_name('base.html', 'ui/modern/compat_base.html') == 'base.html'
        assert ui.modern_name('ui/modern/base.html', 'ui/modern/compat_base.html') == 'ui/modern/base.html'
        assert ui.modern_name('base.html', None) == ui.SHELL

    def test_a_code_themes_override_never_applies(self, app, people, monkeypatch):
        from app import theme_code
        configure(default_ui='modern')
        monkeypatch.setattr(theme_code, 'override_for', lambda name: pytest.fail(f'override asked for {name}'))
        page(client_for(app))

    def test_outside_a_modern_render_names_are_classic(self, app, people):
        """A classic template Flask renders directly (an email, an error page) keeps its own base on a modern domain."""
        from app import theme_code
        configure(default_ui='modern')
        with app.test_request_context():
            assert ui.current_ui() == ui.MODERN and not ui.rendering_modern()
            assert theme_code.join_path('base.html', 'errors/404.html') == 'base.html'

    def test_the_rendering_count_unwinds_after_an_error(self, app, people, monkeypatch):
        configure(default_ui='modern')
        with app.test_request_context():
            monkeypatch.setattr(ui.flask, 'render_template', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('x')))
            with pytest.raises(RuntimeError):
                ui.render_modern('index.html', {})
            assert not ui.rendering_modern()

    def test_the_modern_page_has_no_domain_css_or_theme_script(self, app, people):
        """MU4, MU11: a domain's raw CSS and JS and the classic theme stay with the classic UI."""
        configure(default_ui='modern', additional_css='.domain-own { color: teal }', additional_js='window.domainOwn=1')
        html = page(client_for(app, people['member'])).decode()
        assert 'domain-own' not in html and 'domainOwn' not in html

    def test_a_members_own_css_still_applies(self, app, people):
        configure(default_ui='modern')
        people['member'].additional_css = '.mine { color: purple }'
        db.session.commit()
        assert '.mine { color: purple }' in page(client_for(app, people['member'])).decode()

    def test_the_classic_page_is_untouched_when_modern_is_off(self, app, people):
        html = page(client_for(app, people['member'])).decode()
        assert 'm-rail' not in html and 'css/modern' not in html
        assert 'Try the modern interface' not in html


# --- the chrome (task 4) ---

class TestChrome:
    def test_the_mode_pill_marks_the_current_mode(self, app, people):
        configure(default_ui='modern')
        modes = page(client_for(app)).find('nav', class_='m-modes')
        current = modes.find(attrs={'aria-current': 'page'})
        assert current.get_text(strip=True) == 'Community'
        assert modes.find('a', string='Microblog')['href'] == '/c/microblogs'
        assert modes.find('span', class_='m-mode-soon')   # Tube is not a link until P3

    @pytest.mark.parametrize('path, mode', [('/c/microblogs', 'microblog'), ('/c/microblogs/x', 'microblog'),
                                            ('/c/microblogsfans', 'community'), ('/', 'community')])
    def test_current_mode(self, app, path, mode):
        with app.test_request_context(path):
            assert ui.current_mode() == mode

    def test_visitors_get_log_in_and_register(self, app, people):
        configure(default_ui='modern')
        rail = page(client_for(app)).find('nav', class_='m-rail')
        assert rail.find('a', href='/auth/login') and rail.find('a', href='/auth/instance_chooser')
        assert not rail.find('a', href='/notifications')

    def test_members_get_their_navigation_and_an_unread_count(self, app, people):
        configure(default_ui='modern')
        member = people['member']
        member.unread_notifications = 3
        db.session.commit()
        rail = page(client_for(app, member)).find('nav', class_='m-rail')
        assert ' '.join(rail.find('a', href='/notifications').find(class_='m-badge').stripped_strings) == ', 3 unread'
        assert rail.find('a', href='/user/settings') and rail.find('a', href='/bookmarks')
        assert not rail.find('a', href='/admin/')

    def test_an_admin_gets_the_admin_link(self, app, people):
        configure(default_ui='modern')
        rail = page(client_for(app, people['admin'])).find('nav', class_='m-rail')
        assert rail.find('a', href='/admin/')

    def test_every_page_offers_switching_to_classic(self, app, people):
        configure(default_ui='modern')
        form = page(client_for(app)).find('form', class_='m-switch')
        assert form['action'] == '/ui/switch' and form['method'] == 'post'
        assert form.find('input', attrs={'name': 'ui'})['value'] == 'classic'
        assert form.find('input', attrs={'name': 'csrf_token'})['value']

    def test_flashes_are_announced(self, app, people):
        configure(default_ui='modern')
        client = client_for(app)
        with client.session_transaction() as session:
            session['_flashes'] = [('error', 'Broken'), ('odd', 'Odd category')]
        flashes = page(client).find(class_='m-flashes')
        assert flashes['role'] == 'status'
        assert [p['class'][-1] for p in flashes.find_all('p')] == ['m-notice-error', 'm-notice-info']


# --- the viewer's own settings (MU5) ---

class TestViewer:
    @pytest.mark.parametrize('cookie, expected', [('1.25', 125.0), ('0.5', 50.0), ('3', 300.0), ('0.49', None),
                                                  ('3.01', None), ('nan', None), ('inf', None), ('1}body{', None), ('1e400', None),
                                                  ('', None)])
    def test_the_font_size_cookie_is_only_a_number(self, app, cookie, expected):
        with app.test_request_context(headers={'Cookie': f'fontSize={cookie}'}):
            assert ui.viewer_font_scale() == expected

    def test_no_cookie_and_no_request(self, app):
        assert ui.viewer_font_scale() is None
        with app.test_request_context():
            assert ui.viewer_font_scale() is None

    def test_the_viewer_layer_carries_size_and_font(self, app, people):
        configure(default_ui='modern')
        member = people['member']
        member.font = 'atkinson'
        db.session.commit()
        client = client_for(app, member)
        client.set_cookie('fontSize', '1.5', domain=HOST)
        html = page(client).decode()
        assert '@layer viewer' in html and 'font-size: 150.0%' in html and 'Atkinson' in html

    def test_a_hostile_cookie_never_reaches_the_page(self, app, people):
        configure(default_ui='modern')
        client = client_for(app)
        client.set_cookie('fontSize', '1}</style><script>alert(1)</script>', domain=HOST)
        html = page(client).decode()
        assert 'alert(1)' not in html and '@layer viewer' not in html


# --- switching (task 7) ---

class TestSwitch:
    def post(self, app, client, value, token=None):
        forget_login()
        return client.post('/ui/switch', data={'ui': value, 'csrf_token': token if token is not None else csrf(app, client)},
                           headers={'Referer': 'http://localhost/keyboard_shortcuts'})

    def test_a_visitor_switches_for_the_session(self, app, people):
        configure(default_ui='modern')
        client = client_for(app)
        response = self.post(app, client, 'classic')
        assert response.status_code == 302
        cookie = next(h for h in response.headers.getlist('Set-Cookie') if h.startswith('ui='))
        assert cookie.startswith('ui=classic;') and 'HttpOnly' in cookie and 'SameSite=Lax' in cookie
        assert 'Expires' not in cookie   # the browser session only
        assert not is_modern(page(client))

    def test_a_member_switch_is_saved(self, app, people):
        configure(offer_modern_ui=True)
        member = people['member']
        client = client_for(app, member)
        assert self.post(app, client, 'modern').status_code == 302
        assert db.session.get(User, member.id).ui == 'modern'
        assert is_modern(page(client))

    def test_modern_is_refused_where_it_is_not_offered(self, app, people):
        client = client_for(app, people['member'])
        assert self.post(app, client, 'modern').status_code == 400
        assert db.session.get(User, people['member'].id).ui == ''

    @pytest.mark.parametrize('value', ['', 'Modern', 'modern ', 'x' * 500, '<script>'])
    def test_anything_else_is_refused(self, app, people, value):
        configure(offer_modern_ui=True)
        assert self.post(app, client_for(app), value).status_code == 400

    def test_a_bad_csrf_token_is_refused(self, app, people):
        client = client_for(app)
        assert self.post(app, client, 'classic', token='forged').status_code == 400

    def test_get_is_not_allowed(self, app, people):
        assert client_for(app).get('/ui/switch').status_code == 405

    def test_a_refused_switch_sets_nothing(self, app, people):
        response = self.post(app, client_for(app), 'modern')
        assert response.status_code == 400
        assert not [h for h in response.headers.getlist('Set-Cookie') if h.startswith('ui=')]

    def test_it_never_redirects_off_site(self, app, people):
        client = client_for(app)
        forget_login()
        response = client.post('/ui/switch', data={'ui': 'classic', 'csrf_token': csrf(app, client)},
                               headers={'Referer': 'https://evil.example/'})
        assert response.headers['Location'] in ('/', 'http://localhost/')

    def test_classic_offers_the_modern_ui_only_where_it_is_offered(self, app, people):
        member = people['member']
        assert 'Try the modern interface' not in page(client_for(app, member)).decode()
        configure(offer_modern_ui=True)
        form = page(client_for(app, member)).find('button', string='Try the modern interface').find_parent('form')
        assert form['action'] == '/ui/switch' and form.find('input', attrs={'name': 'ui'})['value'] == 'modern'


# --- the settings pages (task 7) ---

class TestUserSettings:
    @pytest.fixture(autouse=True)
    def csrf_on(self, app, monkeypatch):
        monkeypatch.setitem(app.config, 'WTF_CSRF_ENABLED', True)   # the page renders form.csrf_token

    def test_the_choice_is_shown_only_where_modern_is_offered(self, app, people):
        client = client_for(app, people['member'])
        assert not page(client, '/user/settings').find('select', attrs={'name': 'ui'})
        configure(offer_modern_ui=True)
        select = page(client, '/user/settings').find('select', attrs={'name': 'ui'})
        assert [option['value'] for option in select.find_all('option')] == ['', 'classic', 'modern']
        assert select.find_parent('section')['id'] == 'appearance'

    def settings_form(self, app, client):
        soup = page(client, '/user/settings')
        form = soup.find('select', attrs={'name': 'theme'}).find_parent('form')
        data = {}
        for field in form.find_all(['input', 'select', 'textarea']):
            name = field.get('name')
            if not name or field.get('type') == 'submit':
                continue
            if field.name == 'select':
                chosen = field.find('option', selected=True) or field.find('option')
                if field.has_attr('multiple'):
                    continue
                data[name] = chosen['value'] if chosen else ''
            elif field.get('type') == 'checkbox':
                if field.has_attr('checked'):
                    data[name] = field.get('value', 'y')
            elif field.name == 'textarea':
                data[name] = field.get_text()
            else:
                data[name] = field.get('value', '')
        assert data['csrf_token']   # the page's own token, as a browser would post it
        return data

    @pytest.mark.parametrize('posted, offered, stored', [('modern', True, 'modern'), ('classic', False, 'classic'),
                                                          ('', True, ''), ('modern', False, 'start'),
                                                          ('nonsense', True, 'start')])
    def test_saving_the_choice(self, app, people, posted, offered, stored):
        member = people['member']
        member.ui = 'start'   # a marker: what an unchanged choice leaves
        db.session.commit()
        if offered:
            configure(offer_modern_ui=True)
        client = client_for(app, member)
        client.set_cookie(ui.COOKIE, 'classic', domain=HOST)
        data = self.settings_form(app, client)
        data['ui'] = posted
        forget_login()
        response = client.post('/user/settings', data=data)
        assert response.status_code == 302, response.get_data(as_text=True)[:500]
        assert db.session.get(User, member.id).ui == stored
        cleared = any(header.startswith('ui=;') for header in response.headers.getlist('Set-Cookie'))
        assert cleared is (stored != 'start')


class TestDomainSettings:
    def test_the_fields_save_on_the_first_domain(self, app, admin_domain_branding_domains, admin_domain_branding_admin):
        from tests.test_admin_domain_branding import save
        first = admin_domain_branding_domains['first']
        response = save(admin_domain_branding_admin, first, default_ui='modern', offer_modern_ui='yes', contact_email=CONTACT)
        assert response.status_code == 302
        row = first_config()
        db.session.refresh(row)
        assert (row.default_ui, row.offer_modern_ui) == ('modern', True)

    def test_a_sister_may_inherit_or_set_its_own(self, app, admin_domain_branding_domains, admin_domain_branding_admin):
        from app.domain_config import own_config
        from tests.test_admin_domain_branding import save
        shop = admin_domain_branding_domains['shop']
        save(admin_domain_branding_admin, shop, default_ui='modern', offer_modern_ui='no')
        db.session.expire_all()
        assert (own_config(shop.id).default_ui, own_config(shop.id).offer_modern_ui) == ('modern', False)
        save(admin_domain_branding_admin, shop, default_ui='', offer_modern_ui='')
        db.session.expire_all()
        assert (own_config(shop.id).default_ui, own_config(shop.id).offer_modern_ui) == (None, None)

    @pytest.mark.parametrize('posted', [{'default_ui': 'fancy', 'offer_modern_ui': 'maybe'}, {}])
    def test_a_value_not_on_offer_keeps_what_is_stored(self, app, admin_domain_branding_domains,
                                                       admin_domain_branding_admin, posted):
        from tests.test_admin_domain_branding import save
        first = admin_domain_branding_domains['first']
        configure(default_ui='modern', offer_modern_ui=True)
        save(admin_domain_branding_admin, first, contact_email=CONTACT, **posted)
        row = first_config()
        db.session.refresh(row)
        assert (row.default_ui, row.offer_modern_ui) == ('modern', True)

    def test_the_first_domain_never_stores_a_blank(self, app, admin_domain_branding_domains,
                                                   admin_domain_branding_admin):
        from tests.test_admin_domain_branding import save
        first = admin_domain_branding_domains['first']
        save(admin_domain_branding_admin, first, default_ui='', offer_modern_ui='', contact_email=CONTACT)   # '' is not offered there
        row = first_config()
        db.session.refresh(row)
        assert (row.default_ui, row.offer_modern_ui) == ('classic', False)

    def test_the_page_shows_the_stored_values(self, app, admin_domain_branding_domains, admin_domain_branding_admin):
        client, _token = admin_domain_branding_admin
        configure(default_ui='modern', offer_modern_ui=True)
        first = admin_domain_branding_domains['first']
        forget_login()
        soup = BeautifulSoup(client.get(f'/admin/site?domain={first.id}').get_data(as_text=True), 'html.parser')
        assert soup.find('select', attrs={'name': 'default_ui'}).find('option', selected=True)['value'] == 'modern'
        assert soup.find('select', attrs={'name': 'offer_modern_ui'}).find('option', selected=True)['value'] == 'yes'

    def test_a_sisters_page_offers_inheriting(self, app, admin_domain_branding_domains, admin_domain_branding_admin):
        client, _token = admin_domain_branding_admin
        shop = admin_domain_branding_domains['shop']
        forget_login()
        soup = BeautifulSoup(client.get(f'/admin/site?domain={shop.id}').get_data(as_text=True), 'html.parser')
        options = [o['value'] for o in soup.find('select', attrs={'name': 'offer_modern_ui'}).find_all('option')]
        assert options == ['', 'no', 'yes']

    def test_the_choices(self):
        from app.admin.routes import ui_setting_choices
        with __import__('flask').current_app.test_request_context():
            first, offer_first = ui_setting_choices(True)
            sister, offer_sister = ui_setting_choices(False)
        assert [v for v, _ in first] == ['classic', 'modern'] and [v for v, _ in offer_first] == ['no', 'yes']
        assert [v for v, _ in sister][0] == '' and [v for v, _ in offer_sister][0] == ''


# --- the style guide (task 8) ---

class TestStyleguide:
    def test_it_is_not_found_where_modern_is_not_offered(self, app, people):
        assert client_for(app).get('/ui/styleguide').status_code == 404

    def test_it_shows_every_component_and_the_contrast_table(self, app, people):
        from app.tokens.schema import PAIRS, ROLES
        configure(offer_modern_ui=True)
        soup = page(client_for(app), '/ui/styleguide')
        assert is_modern(soup)
        for component in ('m-button', 'm-modes', 'm-tabs', 'm-card', 'm-chip', 'm-input', 'm-notice', 'm-pager'):
            assert soup.find(class_=component), component
        assert len(soup.find_all('li', class_='m-swatch')) == len(ROLES)
        assert len(soup.find('table').find('tbody').find_all('tr')) == len(PAIRS)


# --- direct renderers stay a decision ---

def test_every_direct_flask_renderer_is_listed():
    pattern = re.compile(r'flask\.render_template\b|from flask import[^\n]*\brender_template\b')
    found = {str(path.relative_to(REPO)) for path in (REPO / 'app').rglob('*.py') if pattern.search(path.read_text())}
    assert found == set(ui.DIRECT_RENDERERS)


def test_ui_choices_and_globals(app):
    with app.test_request_context():
        assert [value for value, _label in ui.ui_choices()] == ['', 'classic', 'modern']
    for name in ('ui', 'ui_mode', 'viewer_font_scale', 'token_stylesheets', 'microblogs_name', 'modern_offered'):
        assert name in app.jinja_env.globals


def test_set_choice_and_forget_choice(app, people):
    from flask import Response
    with app.test_request_context():
        response = Response()
        assert ui.set_choice('modern', response) is False and not response.headers.getlist('Set-Cookie')
        assert ui.set_choice('classic', response) is True
        ui.forget_choice(response)   # no cookie came with this request: nothing to delete
        assert len(response.headers.getlist('Set-Cookie')) == 1
    with app.test_request_context(headers={'Cookie': 'ui=classic'}):
        response = Response()
        ui.forget_choice(response)
        assert response.headers.getlist('Set-Cookie')[0].startswith('ui=;')
    ui.forget_choice(Response())   # outside a request
