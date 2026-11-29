"""A moderator's and an admin's counts in Lemmy's API for Jerboa (spec 2026-11-10-lemmy-v3-design, ruling L2): zero,
so the badge Jerboa asks for on every start never errs. A moderator removes, locks and features a post and removes a
comment through alpha's handlers (the app behavior matrix's gap: Jerboa's moderator menu); the report queue and bans
stay on the web."""
import uuid

import pytest

from app import cache, db
from app.models import CommunityMember
from tests import lemmy_app_contract as contract
from tests.factories import make_community, make_post, make_post_reply, make_user


@pytest.fixture
def world(app, api_baseline, monkeypatch):
    monkeypatch.setitem(app.config, 'ENABLE_ALPHA_API', 'true')
    cache.clear()
    person = make_user(None, 'lemmymoderator', local=True)
    return {'client': app.test_client(), 'headers': {'Authorization': f'Bearer {person.encode_jwt_token()}'}}


@pytest.mark.parametrize('path,model', [('/api/v3/user/report_count', 'GetReportCountResponse'),
                                        ('/api/v3/admin/registration_application/count',
                                         'GetUnreadRegistrationApplicationCountResponse')])
def test_the_counts_are_zero_and_need_a_login(world, path, model):
    response = world['client'].get(path, headers=world['headers'])
    body = response.get_json()
    assert response.status_code == 200 and contract.problems(body, model) == []
    assert not any(value for key, value in body.items() if key != 'community_id')
    refused = world['client'].get(path)
    assert refused.status_code == 400 and refused.get_json() == {'error': 'incorrect_login'}


@pytest.mark.parametrize('path', ['/api/v3/post/report/list', '/api/v3/community/ban_user'])
def test_moderating_is_not_served(world, path):
    response = world['client'].post(path, json={}, headers=world['headers'])
    assert response.status_code == 404 and response.get_json() == {'error': 'not_found'}


def test_a_token_is_validated(world):
    response = world['client'].get('/api/v3/user/validate_auth', headers=world['headers'])
    assert response.status_code == 200 and response.get_json() == {'success': True}
    refused = world['client'].get('/api/v3/user/validate_auth', headers={'Authorization': 'Bearer nonsense'})
    assert refused.status_code == 400 and refused.get_json() == {'error': 'incorrect_login'}


@pytest.fixture
def moderated(app, api_baseline, monkeypatch):
    monkeypatch.setitem(app.config, 'ENABLE_ALPHA_API', 'true')
    cache.clear()
    moderator, author = make_user(None, 'lemmymod', local=True), make_user(None, 'lemmymodded', local=True)
    community = make_community('lemmymodded')
    db.session.add(CommunityMember(user_id=moderator.id, community_id=community.id, is_moderator=True))
    post = make_post(community, author, ap_id=f'https://test.piefed.local/post/{uuid.uuid4().hex[:10]}')
    reply = make_post_reply(post, author, body='a comment')
    reply.path, reply.depth = [0, reply.id], 0
    db.session.commit()
    return {'post': post, 'reply': reply, 'author': author, 'client': app.test_client(),
            'headers': {'Authorization': f'Bearer {moderator.encode_jwt_token()}'},
            'theirs': {'Authorization': f'Bearer {author.encode_jwt_token()}'}}


def _moderate(world, path, body, model, headers=None):
    response = world['client'].post(path, json=body, headers=headers or world['headers'])
    assert response.status_code == 200, response.get_data(as_text=True)
    assert (found := contract.problems(response.get_json(), model)) == [], found
    return response.get_json()


def test_a_moderator_removes_and_restores_a_post(moderated):
    post = moderated['post']
    removed = _moderate(moderated, '/api/v3/post/remove', {'post_id': post.id, 'removed': True, 'reason': 'Spam'},
                        'PostResponse')
    assert removed['post_view']['post']['removed'] is True and post.deleted is True
    restored = _moderate(moderated, '/api/v3/post/remove', {'post_id': post.id, 'removed': False}, 'PostResponse')
    assert restored['post_view']['post']['removed'] is False and post.deleted is False


def test_a_moderator_removes_a_comment(moderated):
    reply = moderated['reply']
    removed = _moderate(moderated, '/api/v3/comment/remove', {'comment_id': reply.id, 'removed': True},
                        'CommentResponse')
    assert removed['comment_view']['comment']['removed'] is True and reply.deleted is True


def test_a_moderator_locks_and_features_a_post(moderated):
    post = moderated['post']
    locked = _moderate(moderated, '/api/v3/post/lock', {'post_id': post.id, 'locked': True}, 'PostResponse')
    assert locked['post_view']['post']['locked'] is True and post.comments_enabled is False
    featured = _moderate(moderated, '/api/v3/post/feature', {'post_id': post.id, 'featured': True,
                                                             'feature_type': 'Community'}, 'PostResponse')
    assert featured['post_view']['post']['featured_community'] is True and post.sticky is True


@pytest.mark.parametrize('path, body', [('/api/v3/post/remove', {'removed': True}),
                                        ('/api/v3/comment/remove', {'removed': True}),
                                        ('/api/v3/post/lock', {'locked': True}),
                                        ('/api/v3/post/feature', {'featured': True, 'feature_type': 'Community'})])
def test_only_a_moderator_moderates(moderated, path, body):
    key = 'comment_id' if 'comment' in path else 'post_id'
    body = {**body, key: (moderated['reply'] if key == 'comment_id' else moderated['post']).id}
    response = moderated['client'].post(path, json=body, headers=moderated['theirs'])
    assert response.status_code == 400 and moderated['post'].deleted is False and moderated['reply'].deleted is False
    assert moderated['client'].post(path, json=body).status_code == 400   # nobody signed in
