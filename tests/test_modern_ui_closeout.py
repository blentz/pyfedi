"""Modern UI P1 close-out: the classic features P1 left out, ported (quote cards, reactions, translate, the AI check,
markdown source, flair, hover cards, the admin's charts, the settings search and font size, the compose editor)."""
import pytest
from flask import g

from app import db
from tests.factories import make_post, make_post_reply
from tests.test_modern_ui_pages import fetch, is_ported, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.usefixtures('site')


@pytest.fixture
def quoting(world):  # noqa: F811
    """A second post in the community whose body quotes the first."""
    target = world['post']
    post = make_post(world['community'], world['member'], 'https://test.piefed.local/post/2', title='A REPLY POST')
    post.body_html = '<p>see this</p>'
    post.quote_ap_id = target.ap_id
    db.session.commit()
    g.pop('quote_targets', None)
    return post


class TestQuoteCards:
    def test_the_post_page_shows_a_card(self, app, world, quoting):
        response, soup = fetch(app, f'/post/{quoting.id}')
        assert response.status_code == 200 and is_ported(soup)
        card = soup.find('blockquote', class_='m-quote')
        assert card.find('a', class_='m-quote-text')['href'] == f"/post/{world['post'].id}"
        assert card.find('a', href=f"/u/{world['member'].link()}")
        assert card.find('time')

    def test_an_unknown_target_is_a_plain_link(self, app, world, quoting):
        quoting.quote_ap_id = 'https://nowhere.test/1'
        db.session.commit()
        _response, soup = fetch(app, f'/post/{quoting.id}')
        line = soup.find('p', class_='m-quote-line')
        assert line.find('a')['href'] == 'https://nowhere.test/1' and 'nofollow' in line.find('a')['rel']
        assert not soup.find('blockquote', class_='m-quote')

    def test_a_post_quoting_nothing_shows_none(self, app, world):
        _response, soup = fetch(app, f"/post/{world['post'].id}")
        assert not soup.find(class_='m-quote')

    def test_a_feed_card_shows_it_unless_a_warning_hides_the_body(self, app, world, quoting):
        _response, soup = fetch(app, '/home/new/all', world['member'])
        assert soup.find('article', id=f'post_{quoting.id}').find('blockquote', class_='m-quote')
        quoting.content_warning = 'spoilers'
        db.session.commit()
        _response, soup = fetch(app, '/home/new/all', world['member'])
        assert not soup.find('article', id=f'post_{quoting.id}').find(class_='m-quote')

    def test_a_comment_shows_what_it_quotes(self, app, world):
        reply = make_post_reply(world['post'], world['member'], 'quoting')
        reply.body_html = '<p>quoting</p>'
        reply.quote_ap_id = 'https://nowhere.test/2'
        db.session.commit()
        _response, soup = fetch(app, f"/post/{world['post'].id}")
        comment = soup.find('li', id=f'comment_{reply.id}')
        assert comment.find('p', class_='m-quote-line')


class TestSettingsScripts:
    def test_the_search_box_and_size_buttons_wait_for_their_scripts(self, app, world):
        response, soup = fetch(app, '/user/settings', world['member'])
        assert response.status_code == 200 and is_ported(soup)
        search = soup.find(class_='settings_search')
        assert search.has_attr('hidden') and search.find('input', type='search', id='settings-search')
        assert not search.find('input').has_attr('name')   # never sent with the form
        assert search.find(attrs={'aria-live': 'polite'})['data-many'] == '{n} settings match.'
        sizes = soup.find(class_='font_size')
        assert sizes.has_attr('hidden') and sizes.find_parent('section')['id'] == 'appearance'
        assert [b['data-step'] for b in sizes.find_all('button')] == ['-1', '1', '0']
        assert all(b['type'] == 'button' for b in sizes.find_all('button'))
        assert sizes.find(attrs={'aria-live': 'polite'})['data-template'] == 'Text size: {n}%'
        scripts = [s['src'].split('?')[0] for s in soup.find_all('script', type='module')]
        assert '/static/js/settings_search.js' in scripts and '/static/js/font_size.js' in scripts
        nonce = soup.find('script', src=lambda v: v and 'font_size.js' in v)['nonce']
        assert nonce
