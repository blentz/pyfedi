"""The direct timeline (a person's chat messages as direct statuses) and a chat message in v2's grouped
notifications."""
import re
from unittest.mock import patch

import pytest

from app import db
from app.models import ChatMessage
from app.oauth_server import tokens
from tests.factories import make_follow, make_user


@pytest.fixture
def world(app, api_baseline):
    registered, _secret = tokens.register_app('Tusky', ['https://app.example/cb'], 'read write follow', None)
    me, friend, third = (make_user(None, name, local=True, with_keys=True)
                         for name in ('dtme', 'dtfriend', 'dtthird'))
    for person in (me, friend, third):
        person.verified, person.created = True, person.created.replace(year=2020)
    for one, two in ((me, friend), (friend, third)):
        make_follow(one, two)
        make_follow(two, one)
    db.session.commit()
    tokens_of = {person.user_name: tokens.issue_token(registered, person, 'read write follow')[0]
                 for person in (me, friend, third)}
    with patch('app.chat.util.publish_sse_event'):
        yield {'me': me, 'friend': friend, 'third': third, 'tokens': tokens_of, 'client': app.test_client()}


def _call(world, method, path, who='me', **kwargs):
    token = world['tokens'][world[who].user_name]
    return getattr(world['client'], method)(path, headers={'Authorization': f'Bearer {token}'}, **kwargs)


def _direct(world, text, who='me'):
    response = _call(world, 'post', '/api/v1/statuses', who, json={'status': text, 'visibility': 'direct'})
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()['id']


def test_the_direct_timeline_is_the_persons_chat_messages(world):
    first = _direct(world, '@dtfriend one')
    second = _direct(world, '@dtme two', who='friend')
    _direct(world, '@dtthird not mine', who='friend')
    deleted = _direct(world, '@dtfriend gone')
    db.session.get(ChatMessage, int(deleted)).deleted = True
    db.session.commit()
    response = _call(world, 'get', '/api/v1/timelines/direct')
    assert response.status_code == 200
    assert [status['id'] for status in response.get_json()] == [second, first]
    assert all(status['visibility'] == 'direct' for status in response.get_json())
    older = re.search(r'max_id=(\d+)>; rel="next"', response.headers['Link']).group(1)
    assert older == first
    paged = _call(world, 'get', '/api/v1/timelines/direct', query_string={'limit': 1})
    assert [status['id'] for status in paged.get_json()] == [second]
    assert [status['id'] for status in _call(world, 'get', '/api/v1/timelines/direct',
                                             query_string={'max_id': second}).get_json()] == [first]
    assert [status['id'] for status in _call(world, 'get', '/api/v1/timelines/direct',
                                             query_string={'since_id': first}).get_json()] == [second]
    assert [status['id'] for status in _call(world, 'get', '/api/v1/timelines/direct',
                                             query_string={'min_id': '0', 'limit': 1}).get_json()] == [first]
    assert _call(world, 'get', '/api/v1/timelines/direct', query_string={'max_id': first}).get_json() == []
    assert world['client'].get('/api/v1/timelines/direct').status_code == 401


def test_a_chat_message_is_a_grouped_mention_with_its_direct_status(world):
    sent = _direct(world, '@dtme hello', who='friend')
    results = _call(world, 'get', '/api/v2/notifications').get_json()
    [group] = results['notification_groups']
    assert group['type'] == 'mention' and group['status_id'] == sent
    assert [status['id'] for status in results['statuses']] == [sent]
    assert results['statuses'][0]['visibility'] == 'direct'
