"""The admin home's usage counts for the last 24 hours (app/usage_stats.py): anonymous visitors, as unique addresses
that loaded a page signed out and did not sign in from there, and signed-in users seen."""
import logging
import re
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from flask import Response, g
from flask_login import login_user, logout_user
from redis import RedisError

import app as app_pkg
from app import db
from app.clock import utcnow
from app.models import Site, SiteDomain
from app.usage_stats import ANON_KEY, SIGNED_IN_KEY, TTL_SECONDS, address_digest, anonymous_visitors_24h, \
    hour_bucket, record_visit, users_seen_24h, window_buckets
from tests.conftest import forget_login
from tests.factories import grant_permission, limit_role, make_instance, make_user, staff_role

pytestmark = pytest.mark.usefixtures('site')

NOW = datetime(2026, 3, 1, 0, 30)   # half an hour into a day, so the window reaches into the day before


@pytest.fixture
def redis(app, db_session):
    client = app_pkg.redis_client
    if client is None:   # pragma: no cover - the suite always runs with Redis
        pytest.skip('no Redis')

    def clear():
        stale = client.keys('usage:*')
        if stale:
            client.delete(*stale)
    clear()
    yield client
    clear()


@pytest.fixture
def local():
    return make_instance('test.piefed.local')


def page(status=200, mimetype='text/html'):
    return Response('<p>hi</p>', status=status, mimetype=mimetype)


def visit(app, address='203.0.113.7', user=None, response=None, user_agent='Mozilla/5.0', when=NOW):
    """record_visit for one request from `address`, signed in as `user` or signed out."""
    response = response or page()
    with app.test_request_context('/', environ_base={'REMOTE_ADDR': address},
                                  headers={'User-Agent': user_agent}):
        if user is not None:
            login_user(user)
        else:
            logout_user()
        with patch('app.usage_stats.utcnow', return_value=when):
            assert record_visit(response) is response


def members(redis, key, when=NOW):
    return redis.smembers(key.format(hour=hour_bucket(when)))


# --- address_digest ---------------------------------------------------------------------------------------------------

def test_an_address_is_stored_as_a_keyed_hash(app):
    with app.app_context():
        digest = address_digest('203.0.113.7')
        assert re.fullmatch('[0-9a-f]{32}', digest)
        assert digest == address_digest(' 203.0.113.7 ')
        assert digest != address_digest('203.0.113.8')
        with patch.dict(app.config, {'SECRET_KEY': b'another key'}):
            assert address_digest('203.0.113.7') != digest


def test_an_ipv6_client_is_counted_by_its_64(app):
    with app.app_context():
        assert address_digest('2001:db8:1:2::1') == address_digest('2001:db8:1:2:ffff::9')
        assert address_digest('2001:db8:1:2::1') != address_digest('2001:db8:1:3::1')


def test_an_ipv4_mapped_address_is_its_ipv4_address(app):
    with app.app_context():
        assert address_digest('::ffff:203.0.113.7') == address_digest('203.0.113.7')


@pytest.mark.parametrize('address', ['', 'not an address', '203.0.113'])
def test_no_address_or_a_bad_one_has_no_digest(app, address):
    with app.app_context():
        assert address_digest(address) is None


# --- window_buckets ---------------------------------------------------------------------------------------------------

def test_the_window_is_this_hour_and_the_23_before_it():
    buckets = window_buckets(NOW)
    assert len(buckets) == 24 == len(set(buckets))
    assert buckets[0] == '2026030100'
    assert buckets[1] == '2026022823'
    assert buckets[-1] == '2026022801'


# --- record_visit -----------------------------------------------------------------------------------------------------

def test_a_signed_out_page_view_is_recorded_as_anonymous(app, redis):
    visit(app)
    with app.app_context():
        assert members(redis, ANON_KEY) == {address_digest('203.0.113.7')}
    assert members(redis, SIGNED_IN_KEY) == set()
    assert 0 < redis.ttl(ANON_KEY.format(hour=hour_bucket(NOW))) <= TTL_SECONDS


def test_a_signed_in_request_is_recorded_as_signed_in(app, redis, local):
    user = make_user(local, 'reader', local=True)
    db.session.commit()
    visit(app, user=user, response=page(mimetype='application/json'))   # any signed-in request, not just a page
    with app.app_context():
        assert members(redis, SIGNED_IN_KEY) == {address_digest('203.0.113.7')}
    assert members(redis, ANON_KEY) == set()


@pytest.mark.parametrize('response', [page(status=404), page(status=500), page(mimetype='application/activity+json'),
                                      page(mimetype='application/json'), page(mimetype='text/css'),
                                      page(mimetype='application/rss+xml')])
def test_only_a_page_served_counts_as_a_visit(app, redis, response):
    visit(app, response=response)
    assert redis.keys('usage:*') == []


def test_a_redirect_counts(app, redis):
    visit(app, response=page(status=302))
    assert len(members(redis, ANON_KEY)) == 1


@pytest.mark.parametrize('user_agent', ['Googlebot/2.1', 'meta-externalagent/1.1', 'Mozilla/5.0 (compatible; bingbot)'])
def test_a_crawler_is_not_a_visitor(app, redis, user_agent):
    visit(app, user_agent=user_agent)
    assert redis.keys('usage:*') == []


def test_no_address_records_nothing(app, redis):
    """An onion request has no address of its own (app.get_ip_address answers '')."""
    with patch('app.get_ip_address', return_value=''):
        visit(app)
    assert redis.keys('usage:*') == []


def test_without_redis_a_visit_records_nothing(app, monkeypatch):
    monkeypatch.setattr(app_pkg, 'redis_client', None)
    visit(app)   # and the response goes out unchanged


def test_a_redis_failure_is_logged_and_the_response_goes_out(app, monkeypatch, caplog):
    class Broken:
        def pipeline(self, transaction):
            raise RedisError('down')
    monkeypatch.setattr(app_pkg, 'redis_client', Broken())
    with caplog.at_level(logging.WARNING):
        visit(app)
    assert 'usage stats: could not record a visit: down' in caplog.text


def test_the_hook_records_a_real_request(app, redis, local):
    """Wired in as an after_request hook: a signed-out page, then the admin home signed in, from one address."""
    forget_login()
    client = app.test_client()
    assert client.get('/about', environ_base={'REMOTE_ADDR': '198.51.100.4'}).status_code == 200
    with app.app_context():
        digest = address_digest('198.51.100.4')
    assert any(digest in redis.smembers(key) for key in redis.keys('usage:anon:*'))

    admin = make_user(local, 'theadmin', local=True)
    db.session.commit()
    g.admin_ids = [admin.id]
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    forget_login()   # the signed-out request above left its anonymous user behind
    with patch('app.admin.routes.render_template', return_value='rendered'):
        client.get('/admin/', environ_base={'REMOTE_ADDR': '198.51.100.4'})
    assert any(digest in redis.smembers(key) for key in redis.keys('usage:signed-in:*'))
    assert anonymous_visitors_24h() == 0   # it signed in, so it is no longer anonymous


# --- anonymous_visitors_24h -------------------------------------------------------------------------------------------

def test_anonymous_visitors_are_unique_and_exclude_those_who_signed_in(app, redis, local):
    user = make_user(local, 'reader', local=True)
    db.session.commit()
    for address in ('203.0.113.1', '203.0.113.2', '203.0.113.2', '203.0.113.3'):
        visit(app, address=address)
    visit(app, address='203.0.113.1', when=NOW - timedelta(hours=5))   # the same address in another hour: still one
    visit(app, address='203.0.113.3', user=user, when=NOW - timedelta(hours=20))   # signed in there: not anonymous
    assert anonymous_visitors_24h(NOW) == 2
    assert redis.keys('usage:tmp:*') == []   # the working sets are gone


def test_the_window_is_the_last_24_hours(app, redis):
    visit(app, address='203.0.113.1', when=NOW - timedelta(hours=23))   # the window's first hour
    visit(app, address='203.0.113.2', when=NOW - timedelta(hours=24))   # the hour before it
    visit(app, address='203.0.113.3', when=NOW + timedelta(hours=1))    # not yet
    assert anonymous_visitors_24h(NOW) == 1


def test_a_sign_in_outside_the_window_does_not_count(app, redis, local):
    user = make_user(local, 'reader', local=True)
    db.session.commit()
    visit(app, address='203.0.113.1')
    visit(app, address='203.0.113.1', user=user, when=NOW - timedelta(hours=30))
    assert anonymous_visitors_24h(NOW) == 1


def test_no_visits_count_none(app, redis):
    assert anonymous_visitors_24h(NOW) == 0


def test_the_window_ends_now_by_default(app, redis):
    with patch('app.usage_stats.utcnow', return_value=NOW):
        visit(app)
        assert anonymous_visitors_24h() == 1


def test_without_redis_the_count_is_unknown(app, monkeypatch):
    monkeypatch.setattr(app_pkg, 'redis_client', None)
    assert anonymous_visitors_24h(NOW) is None


def test_a_redis_failure_makes_the_count_unknown(app, monkeypatch, caplog):
    class Broken:
        def pipeline(self, transaction):
            raise RedisError('down')
    monkeypatch.setattr(app_pkg, 'redis_client', Broken())
    with app.app_context(), caplog.at_level(logging.WARNING):
        assert anonymous_visitors_24h(NOW) is None
    assert 'usage stats: could not count anonymous visitors: down' in caplog.text


# --- users_seen_24h ---------------------------------------------------------------------------------------------------

def test_users_seen_are_local_accounts_active_in_the_last_24_hours(app, local):
    remote = make_instance('remote.example')
    now = utcnow()
    seen = make_user(local, 'seen', local=True)
    seen.last_seen = now - timedelta(hours=23)
    unverified = make_user(local, 'unverified', local=True)
    unverified.verified = False
    unverified.last_seen = now - timedelta(minutes=1)
    stale = make_user(local, 'stale', local=True)
    stale.last_seen = now - timedelta(hours=25)
    banned = make_user(local, 'banned', local=True)
    banned.banned = True
    banned.last_seen = now
    deleted = make_user(local, 'deleted', local=True)
    deleted.deleted = True
    deleted.last_seen = now
    federated = make_user(remote, 'federated')
    federated.last_seen = now
    db.session.commit()
    assert users_seen_24h() == 2   # seen and unverified


# --- the admin home ---------------------------------------------------------------------------------------------------

@pytest.fixture
def admin_home(app, db_session, local):
    db.session.get(Site, 1).private_instance = False
    admin = make_user(local, 'theadmin', local=True)
    db.session.commit()
    g.admin_ids = [admin.id]
    forget_login()
    client = app.test_client()
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    return client


def _usage(html):
    return re.search(r'<h3>Usage in the last 24 hours</h3>\s*<p id="usage-users-seen">(.*?)</p>\s*'
                     r'<p id="usage-anonymous">(.*?)</p>', html, re.S).groups()


def test_the_admin_home_shows_the_counts_beside_resource_usage(admin_home):
    with patch('app.admin.routes.anonymous_visitors_24h', return_value=12), \
            patch('app.admin.routes.users_seen_24h', return_value=3):
        html = admin_home.get('/admin/').get_data(as_text=True)
    assert _usage(html) == ('Signed-in users seen: 3', 'Anonymous visitors (unique IP addresses): 12')
    assert html.index('Resource usage') < html.index('Usage in the last 24 hours') < html.index('Installed Plugins')


def test_the_admin_home_says_when_the_anonymous_count_is_unavailable(admin_home):
    with patch('app.admin.routes.anonymous_visitors_24h', return_value=None):
        html = admin_home.get('/admin/').get_data(as_text=True)
    assert _usage(html)[1] == 'Anonymous visitors (unique IP addresses): unavailable'


def _client_for(app, user):
    forget_login()
    client = app.test_client()
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
    return client


def test_a_holder_of_change_instance_settings_sees_the_counts(app, admin_home, local):
    """Not only user 1: an instance-wide grant of the permission."""
    settings = make_user(local, 'settings', local=True)
    settings.verified = True
    db.session.commit()
    grant_permission(settings, 'change instance settings')
    with patch('app.admin.routes.anonymous_visitors_24h', return_value=4), \
            patch('app.admin.routes.users_seen_24h', return_value=2):
        html = _client_for(app, settings).get('/admin/').get_data(as_text=True)
    assert _usage(html) == ('Signed-in users seen: 2', 'Anonymous visitors (unique IP addresses): 4')


@pytest.mark.parametrize('give', ['staff', 'domain admin'])
def test_others_on_the_dashboard_get_no_counts_and_none_are_made(app, admin_home, local, give):
    """The counts are the whole instance's: Staff, and an admin whose grants reach only some domains, open the
    dashboard but neither see them nor cause them to be counted (security review, 2026-12-03)."""
    holder = make_user(local, 'holder', local=True)
    holder.verified = True
    if give == 'staff':
        holder.roles.append(staff_role())
        db.session.commit()
    else:
        db.session.commit()
        role = grant_permission(holder, 'administer all users')
        hosted = SiteDomain(domain='hosted.example', scheme='https', federates=True)
        db.session.add(hosted)
        db.session.commit()
        limit_role(role, hosted)   # an admin of one hosted domain
    with patch('app.admin.routes.anonymous_visitors_24h') as anonymous, \
            patch('app.admin.routes.users_seen_24h') as seen:
        response = _client_for(app, holder).get('/admin/')
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'Resource usage' in html
    assert 'Usage in the last 24 hours' not in html and 'usage-anonymous' not in html
    anonymous.assert_not_called()
    seen.assert_not_called()
