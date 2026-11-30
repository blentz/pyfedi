"""Modern UI P1 tasks 6-13: the ported pages, rendered by their real routes with the modern UI on.

Each page is fetched signed out and signed in, and checked for its landmarks, its one h1, the controls the mockups
give it, and that it is the modern template, not the compatibility shell.
"""
import pytest
from bs4 import BeautifulSoup

from app import db
from app.models import Site
from tests.conftest import forget_login
from tests.factories import make_community, make_community_member, make_instance, make_post, make_user
from tests.test_admin_site_profile import login
from tests.test_modern_ui import configure

pytestmark = pytest.mark.usefixtures('site')


@pytest.fixture
def world(app, db_session):
    site = db.session.get(Site, 1)
    site.private_instance = False
    db.session.commit()
    local = make_instance('test.piefed.local', software='piefed')
    make_user(local, 'founder', local=True)
    member = make_user(local, 'member', local=True)
    member.verified = True
    community = make_community('woodworking')
    db.session.commit()
    make_community_member(member, community)
    post = make_post(community, member, 'https://test.piefed.local/post/1', title='THE BENCH')
    post.body_html = '<p>where do I start</p>'
    db.session.commit()
    configure(default_ui='modern')
    return {'member': member, 'community': community, 'post': post}


def fetch(app, path, user=None, **kwargs):
    forget_login()
    client = app.test_client()
    if user is not None:
        login(client, user)
    forget_login()
    response = client.get(path, **kwargs)
    return response, BeautifulSoup(response.get_data(as_text=True), 'html.parser')


def is_ported(soup):
    main = soup.find('main', id='m-main')
    return main is not None and 'm-compat' not in (main.get('class') or []) and not soup.find(id='outer_container')


class TestHome:
    @pytest.mark.parametrize('who', [None, 'member'])
    def test_it_is_the_modern_home(self, app, world, who):
        response, soup = fetch(app, '/', world.get(who))
        assert response.status_code == 200 and is_ported(soup)
        assert len(soup.find_all('h1')) == 1
        assert soup.find('nav', attrs={'aria-label': 'Show posts from'})
        sorts = soup.find('nav', attrs={'aria-label': 'Sort posts by'})
        assert sorts.find('a', attrs={'aria-current': 'page'})
        assert soup.find('aside', class_='m-side').find(id='active_communities_card')

    def test_a_visitor_is_invited_to_sign_up(self, app, world):
        _response, soup = fetch(app, '/')
        assert soup.find(string='Create an account to tailor this feed to your interests.')
        tabs = [a.get_text() for a in soup.find('nav', attrs={'aria-label': 'Show posts from'}).find_all('a')]
        assert 'Joined' not in tabs and 'All' in tabs

    def test_a_member_sees_joined_and_the_post(self, app, world):
        _response, soup = fetch(app, '/home/new/all', world['member'])
        tabs = soup.find('nav', attrs={'aria-label': 'Show posts from'})
        assert tabs.find('a', attrs={'aria-current': 'page'}).get_text() == 'All'
        assert 'Joined' in [a.get_text() for a in tabs.find_all('a')]
        card = soup.find('article', id=f"post_{world['post'].id}")
        assert card and card.find(class_='m-post-title').get_text(strip=True) == 'THE BENCH'

    def test_the_top_periods_name_the_current_one(self, app, world):
        _response, soup = fetch(app, '/home/top_1w/all', world['member'])
        more = soup.find('details', class_='m-sort-more')
        assert more.find('summary').get_text(strip=True) == 'Top: Week'
        assert more.find('a', attrs={'aria-current': 'page'})['href'] == '/home/top_1w/all'

    def test_an_empty_feed_says_what_to_do(self, app, world):
        world['post'].deleted = True
        db.session.commit()
        _response, soup = fetch(app, '/home/new/all')
        assert soup.find(class_='m-empty').find('a', href='/communities')

    def test_the_fragment_is_the_modern_one_for_a_modern_page(self, app, world):
        _response, soup = fetch(app, '/home/new/all?fragment=1', world['member'],
                                headers={'HX-Request': 'true', 'X-PF-UI': 'modern'})
        assert soup.find('article', class_='m-post') and not soup.find('html')
        _response, soup = fetch(app, '/home/new/all?fragment=1', world['member'], headers={'HX-Request': 'true'})
        assert not soup.find('article', class_='m-post') and soup.find(class_='post_teaser')   # a shell page's

    def test_classic_is_unchanged(self, app, world):
        configure(default_ui='classic')
        _response, soup = fetch(app, '/')
        assert not soup.find(class_='m-body') and soup.find(id='side_pane')
