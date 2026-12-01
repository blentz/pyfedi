"""A merged community page's theme and post chooser (modern UI plan P7; spec §7.1, MU17, MU18)."""
import pytest
from bs4 import BeautifulSoup

from app import db
from app.merged_theme import choose, current_choice, may_choose, postable, theme_owner
from app.models import CommunityBan, MergedViewTheme
from app.tokens import store
from tests.discovery_fixtures import fresh_cache  # noqa: F401
from tests.test_microblog_live import login
from tests.test_modern_ui import configure
from tests.test_plain_names import csrf, remote_community, world  # noqa: F401 (fixtures)

pytestmark = pytest.mark.usefixtures('db_session', 'site', 'fresh_cache')


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def memes(app, world):  # noqa: F811
    configure(default_ui='modern')
    first = remote_community('memes', 'a.example', subscribers=2)
    second = remote_community('memes', 'b.example', subscribers=1)
    return first, second


def admin_of(app):
    from app.models import User
    admin = db.session.get(User, 1)
    admin.verified, admin.private_key = True, 'a key'
    db.session.commit()
    return admin


def page(response):
    return BeautifulSoup(response.get_data(as_text=True), 'html.parser')


class TestTheChoice:
    def test_the_representative_another_member_or_none(self, app, memes):
        first, second = memes
        with app.test_request_context('/'):
            assert theme_owner(first, [first]) == first.id   # nothing merged
            assert theme_owner(first, [first, second]) == first.id and current_choice([first, second]) == 'representative'
            assert choose([first, second], str(second.id))
            db.session.commit()
            assert theme_owner(first, [first, second]) == second.id and current_choice([first, second]) == str(second.id)
            assert theme_owner(first, [first]) == first.id
            assert choose([first, second], 'none')
            db.session.commit()
            assert theme_owner(first, [first, second]) is None and current_choice([first, second]) == 'none'
            assert choose([first, second], 'representative')
            assert choose([first, second], 'representative')   # nothing stored: nothing to remove
            db.session.commit()
            assert db.session.query(MergedViewTheme).count() == 0
            assert current_choice([]) == 'representative'

    def test_a_choice_no_longer_a_member_falls_back(self, app, memes):
        first, second = memes
        with app.test_request_context('/'):
            choose([first, second], str(second.id))
            db.session.commit()
            third = remote_community('memes', 'c.example')
            assert theme_owner(first, [first, third]) == first.id   # second is not among this reader's members

    def test_only_members_and_the_two_words(self, app, memes):
        first, second = memes
        with app.test_request_context('/'):
            for bad in ('999999', 'nope', '', str(first.id + second.id + 99)):
                assert not choose([first, second], bad)
            assert not choose([first], 'none')

    def test_deleting_the_chosen_community_returns_the_default(self, app, memes):
        first, second = memes
        with app.test_request_context('/'):
            choose([first, second], str(second.id))
            db.session.commit()
            db.session.execute(db.text('DELETE FROM community WHERE id = :id'), {'id': second.id})
            db.session.commit()
            assert db.session.query(MergedViewTheme).count() == 0

    def test_who_may_choose(self, app, world):  # noqa: F811
        from flask_login import AnonymousUserMixin
        assert not may_choose(None) and not may_choose(AnonymousUserMixin()) and not may_choose(world)
        assert may_choose(admin_of(app))


class TestThePage:
    def test_the_form_for_admins_and_the_theme_it_picks(self, app, client, memes):
        first, second = memes
        from app.utils import set_setting
        set_setting('remote_community_themes', True)
        first.theme, second.theme = 'forest', 'trans'
        db.session.commit()
        login(client, admin_of(app))
        shown = page(client.get('/c/memes'))
        form = shown.find(id='merged_theme')
        assert form['action'] == '/community/memes/merged_theme'
        assert [option['value'] for option in form.find_all('option')] == ['representative', str(second.id), 'none']
        assert any('classic/forest.css' in link['href'] for link in shown.find_all('link', rel='stylesheet'))
        assert client.post('/community/memes/merged_theme', data=dict(csrf(app, client), choice=str(second.id))) \
            .status_code == 302
        shown = page(client.get('/c/memes'))
        assert any('classic/trans.css' in link['href'] for link in shown.find_all('link', rel='stylesheet'))
        assert shown.find(id='merged_theme_choice').find('option', selected=True)['value'] == str(second.id)
        client.post('/community/memes/merged_theme', data=dict(csrf(app, client), choice='none'))
        links = [link['href'] for link in page(client.get('/c/memes')).find_all('link', rel='stylesheet')]
        assert not any('classic/' in href for href in links)
        assert client.post('/community/memes/merged_theme', data=dict(csrf(app, client), choice='x')).status_code == 400

    def test_others_see_no_form_and_may_not_post_it(self, app, client, world, memes):  # noqa: F811
        login(client, world)
        assert page(client.get('/c/memes')).find(id='merged_theme') is None
        assert client.post('/community/memes/merged_theme', data=dict(csrf(app, client), choice='none')) \
            .status_code == 404
        login(client, admin_of(app))
        assert client.post('/community/nothing/merged_theme', data=dict(csrf(app, client), choice='none')) \
            .status_code == 404

    def test_a_local_members_set_is_the_context_when_chosen(self, app, client, memes):
        from tests.factories import make_community
        first, second = memes
        local = make_community('memes')
        local.ap_id, local.instance_id = None, 1
        db.session.commit()
        with app.test_request_context('/'):
            store('community', local.id, {'density': {'$type': 'number', '$value': 1.1}})
            db.session.commit()
        links = [link['href'] for link in page(client.get('/c/memes')).find_all('link', rel='stylesheet')]
        assert any(f'/tokens/community/{local.id}.css' in href for href in links)   # the representative's: local leads


class TestTheChooser:
    def test_new_post_asks_which(self, app, client, world, memes):  # noqa: F811
        first, second = memes
        login(client, world)
        chooser = page(client.get('/c/memes')).find(id='post_to')
        hrefs = [link['href'] for link in chooser.find_all('a')]
        assert hrefs == [f'/community/{first.link()}/submit', f'/community/{second.link()}/submit']

    def test_only_where_the_reader_may_post(self, app, client, world, memes):  # noqa: F811
        first, second = memes
        second.restricted_to_mods = True
        db.session.commit()
        login(client, world)
        shown = page(client.get('/c/memes'))
        assert shown.find(id='post_to') is None
        assert shown.find('a', class_='m-button', string='New post')['href'] == f'/community/{first.link()}/submit'
        with app.test_request_context('/'):
            assert postable([first, second], None) == []
            from flask_login import login_user
            login_user(world)
            db.session.add(CommunityBan(user_id=world.id, community_id=first.id))
            db.session.commit()
            assert postable([first, second], world) == []
            second.restricted_to_mods = False
            from app.utils import banned_instances
            from app import cache
            from app.models import InstanceBan
            db.session.add(InstanceBan(user_id=world.id, instance_id=second.instance_id))
            db.session.commit()
            cache.delete_memoized(banned_instances, world.id)
            assert postable([first, second], world) == []
