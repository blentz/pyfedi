"""The instance's documents beyond v1 and v2: extended description, privacy policy and terms (open on a private
instance, as their web pages are), peers, weekly activity and the translator's language pairs."""
from datetime import timedelta
from unittest.mock import patch

import pytest

from app import cache, db
from app.mastodon import about
from app.models import BannedInstances, CmsPage, Post, utcnow
from app.oauth_server import tokens
from tests.factories import make_community, make_instance, make_post, make_user


@pytest.fixture
def world(app, api_baseline):
    registered, _secret = tokens.register_app('Tusky', ['https://app.example/cb'], 'read write', None)
    me = make_user(None, 'aboutme', local=True)
    access, _refresh = tokens.issue_token(registered, me, 'read')
    site = api_baseline.site
    site.private_instance = False
    db.session.commit()
    return {'me': me, 'token': access, 'site': site, 'client': app.test_client()}


def _get(world, path, token=False, **kwargs):
    headers = {'Authorization': f"Bearer {world['token']}"} if token else {}
    return world['client'].get(path, headers=headers, **kwargs)


def _ok(response):
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def test_the_extended_description_is_the_about_page(world):
    shipped = _ok(_get(world, '/api/v1/instance/extended_description'))
    assert set(shipped) == {'content', 'updated_at'} and shipped['updated_at'] == about.UNKNOWN
    page = CmsPage(url='/about', title='About', body='x', body_html='<p>Our place</p>')
    db.session.add(page)
    db.session.commit()
    written = _ok(_get(world, '/api/v1/instance/extended_description'))
    assert written['content'] == '<p>Our place</p>' and written['updated_at'] != about.UNKNOWN
    page.members_only = True
    db.session.commit()
    assert _get(world, '/api/v1/instance/extended_description').status_code == 401
    assert _ok(_get(world, '/api/v1/instance/extended_description', token=True))['content'] == '<p>Our place</p>'


def test_the_privacy_policy_is_the_privacy_page(world):
    shipped = _ok(_get(world, '/api/v1/instance/privacy_policy'))
    assert 'privacy policy' in shipped['content'].lower() and '<main' not in shipped['content']
    page = CmsPage(url='/privacy', title='Privacy', body='x', body_html='<p>We keep little</p>', members_only=True)
    db.session.add(page)
    db.session.commit()
    assert _get(world, '/api/v1/instance/privacy_policy').status_code == 401
    assert _ok(_get(world, '/api/v1/instance/privacy_policy', token=True))['content'] == '<p>We keep little</p>'


def test_the_terms_are_the_sign_up_forms_link(world):
    assert _get(world, '/api/v1/instance/terms_of_service').status_code == 404
    world['site'].tos_url = 'https://example.com/terms?a=1&b=2'
    db.session.commit()
    terms = _ok(_get(world, '/api/v1/instance/terms_of_service'))
    assert 'https://example.com/terms?a=1&amp;b=2' in terms['content'] and terms['effective'] is True
    assert terms['effective_date'] == '1970-01-01' and terms['succeeded_by'] is None
    assert _ok(_get(world, '/api/v1/instance/terms_of_service/2026-11-30')) == terms
    for date in ('1969-12-31', '2026-13-01', 'yesterday'):
        assert _get(world, f'/api/v1/instance/terms_of_service/{date}').status_code == 404


def test_the_documents_are_open_on_a_private_instance_as_their_pages_are(world):
    world['site'].private_instance = True
    db.session.commit()
    cache.clear()
    for path in ('/api/v1/instance/extended_description', '/api/v1/instance/privacy_policy'):
        assert _get(world, path).status_code == 200
    assert _get(world, '/api/v1/instance/peers').status_code == 401
    assert _get(world, '/api/v1/instance/peers', token=True).status_code == 200


def test_the_peers_are_the_servers_met_and_not_lost(world):
    make_instance('peer.example')
    make_instance('lost.example').gone_forever = True
    make_instance('banned.example')
    db.session.add(BannedInstances(domain='banned.example'))
    db.session.commit()
    peers = _ok(_get(world, '/api/v1/instance/peers'))
    assert 'peer.example' in peers and 'lost.example' not in peers and 'banned.example' not in peers
    assert peers == sorted(peers)


def test_activity_is_twelve_weeks_of_local_statuses_sign_ups_and_logins(world):
    community = make_community('activity')
    post = make_post(community, world['me'], ap_id='https://test.piefed.local/post/act1')
    old = make_post(community, world['me'], ap_id='https://test.piefed.local/post/act2')
    old.created_at = utcnow() - timedelta(days=21)
    world['me'].last_seen = utcnow()
    db.session.commit()
    weeks = _ok(_get(world, '/api/v1/instance/activity'))
    assert len(weeks) == 12 and int(weeks[0]['week']) > int(weeks[1]['week'])
    assert all(set(week) == {'week', 'statuses', 'logins', 'registrations'} for week in weeks)
    assert int(weeks[0]['statuses']) >= 1 and int(weeks[0]['logins']) >= 1
    assert sum(int(week['statuses']) for week in weeks) >= 2
    assert post.id and db.session.get(Post, old.id)


def test_translation_languages_are_the_translators_pairs(world, app, monkeypatch):
    monkeypatch.setitem(app.config, 'TRANSLATE_ENDPOINT', '')
    assert _ok(_get(world, '/api/v1/instance/translation_languages')) == {}
    monkeypatch.setitem(app.config, 'TRANSLATE_ENDPOINT', 'http://translate.example')
    cache.clear()
    listed = [{'code': 'en', 'name': 'English', 'targets': ['de', 'en', 'fr']}, {'code': 'de', 'targets': ['en']},
              {'name': 'no code'}, 'junk']
    with patch('app.mastodon.about.LibreTranslateAPI.languages', return_value=listed):
        assert _ok(_get(world, '/api/v1/instance/translation_languages')) == {'en': ['de', 'fr'], 'de': ['en']}
    cache.clear()
    with patch('app.mastodon.about.LibreTranslateAPI.languages', side_effect=OSError('down')):
        assert _ok(_get(world, '/api/v1/instance/translation_languages')) == {}
    v2 = _ok(_get(world, '/api/v2/instance'))
    assert v2['configuration']['translation'] == {'enabled': True}
