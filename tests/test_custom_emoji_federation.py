"""Custom emoji in profiles, reactions, private messages, outgoing tags, the Mastodon client API and the name
templates (spec 2026-12-10-mastodon-custom-emoji)."""
from datetime import timedelta

import httpx
import pytest
from flask import render_template_string

from app import db
from app.activitypub import routes as activitypub_routes
from app.activitypub.routes import process_upvote
from app.activitypub.util import actor_json_to_model, refresh_user_profile_task
from app.mastodon.entities import account, custom_emojis
from app.mastodon.statuses import Page, status
from app.models import ChatMessage, Emoji, PostReplyVote, PostVote
from app.utils import emoji_img, forget_emoji, utcnow
from tests.factories import make_community, make_instance, make_post, make_post_reply, make_site, make_user, \
    peer_actor_json
from tests.test_inbox_dispatch_chat import chat_activity
from tests.test_inbox_dispatch_lock_delete import record_moderation
from tests.test_inbox_dispatch_preamble import dispatch

PEER = 'toot.example'
OTHER = 'other.example'
BLOB = 'https://toot.example/emoji/blobcat.png'
OTHER_BLOB = 'https://other.example/emoji/blobcat.png'
OURS = 'https://cdn.example/blobcat.png'


def tag(name=':blobcat:', url=BLOB):
    return {'type': 'Emoji', 'name': name, 'icon': {'type': 'Image', 'url': url}}


@pytest.fixture
def scene(app, db_session):
    forget_emoji()
    make_site()
    make_instance('piefed.example')                       # row 1: this site's
    peer, other = make_instance(PEER), make_instance(OTHER)
    make_user(peer, 'community_owner')
    community = make_community(host=PEER)
    community.ap_fetched_at = utcnow()
    author = make_user(peer, 'author')
    post = make_post(community, author, ap_id=f'https://{PEER}/objects/1')
    db.session.commit()
    yield {'peer': peer, 'other': other, 'author': author, 'post': post, 'community': community}
    forget_emoji()


def _learned(instance):
    return {(e.token, e.url) for e in Emoji.query.filter_by(instance_id=instance.id)}


# --- profiles -----------------------------------------------------------------------------------------------------

def _person(name='catperson', **fields):
    return peer_actor_json('Person', name=name, server=PEER,
                           fields={'inbox': f'https://{PEER}/users/{name}/inbox', 'name': 'Cat :blobcat:',
                                   'tag': [tag()], **fields})


def test_a_new_remote_persons_bio_and_name_emoji_are_learned_and_drawn(scene):
    user = actor_json_to_model(_person(summary='<p>I like :blobcat:</p>'), 'catperson', PEER)
    db.session.commit()
    assert 'class="custom-emoji"' in user.about_html and BLOB in user.about_html
    assert _learned(scene['peer']) == {(':blobcat:', BLOB)}


def test_a_new_remote_persons_markdown_bio_is_drawn_with_their_emoji(scene):
    user = actor_json_to_model(_person(summary='<p>x</p>', source={'content': 'I like :blobcat:',
                                                                   'mediaType': 'text/markdown'}),
                               'catperson', PEER)
    assert BLOB in user.about_html


def test_a_refreshed_profile_learns_its_emoji_even_without_a_bio(scene, http_mock):
    user = make_user(scene['peer'], 'wakko')
    user.ap_public_url = user.ap_profile_id = f'https://{PEER}/u/wakko'
    db.session.commit()
    http_mock.get(user.ap_public_url).mock(return_value=httpx.Response(200, json={
        'type': 'Person', 'id': user.ap_profile_id, 'preferredUsername': 'wakko', 'name': ':blobcat: Wakko',
        'publicKey': {'publicKeyPem': '-----BEGIN PUBLIC KEY-----x'}, 'tag': [tag()]}))
    refresh_user_profile_task(user.id)
    assert _learned(scene['peer']) == {(':blobcat:', BLOB)}


@pytest.mark.parametrize('fields', [{'summary': '<p>hi :blobcat:</p>'},
                                    {'summary': 'x', 'source': {'content': 'hi :blobcat:',
                                                                'mediaType': 'text/markdown'}}])
def test_a_refreshed_bio_is_drawn_with_its_emoji(scene, http_mock, fields):
    user = make_user(scene['peer'], 'wakko')
    user.ap_public_url = user.ap_profile_id = f'https://{PEER}/u/wakko'
    db.session.commit()
    http_mock.get(user.ap_public_url).mock(return_value=httpx.Response(200, json={
        'type': 'Person', 'id': user.ap_profile_id, 'preferredUsername': 'wakko',
        'publicKey': {'publicKeyPem': '-----BEGIN PUBLIC KEY-----x'}, 'tag': [tag()], **fields}))
    refresh_user_profile_task(user.id)
    db.session.refresh(user)
    assert BLOB in user.about_html


# --- reactions ----------------------------------------------------------------------------------------------------

def test_an_emoji_react_learns_its_image_and_the_reaction_shows_it(app, scene, monkeypatch):
    monkeypatch.setattr(activitypub_routes, 'announce_activity_to_followers', lambda *a, **k: None)
    voter = make_user(scene['peer'], 'voter')
    process_upvote(voter, False, {'id': f'https://{PEER}/r/1', 'type': 'EmojiReact', 'object': scene['post'].ap_id,
                                  'content': ':blobcat:', 'tag': [tag()]}, False)
    assert _learned(scene['peer']) == {(':blobcat:', BLOB)}
    db.session.refresh(scene['post'])
    assert scene['post'].emoji_reactions[0]['url'] == BLOB


def test_a_relayed_emoji_react_teaches_nothing(app, scene, monkeypatch):
    """A relay (an Announce) could put its own image under the reactor's server, so only the reactor's own server's
    word is learned. The reaction is still recorded, drawn with what is already known."""
    monkeypatch.setattr(activitypub_routes, 'announce_activity_to_followers', lambda *a, **k: None)
    db.session.add(Emoji(instance_id=scene['peer'].id, token=':blobcat:', url=BLOB))
    db.session.commit()
    voter = make_user(scene['peer'], 'voter')
    react = {'type': 'EmojiReact', 'object': scene['post'].ap_id, 'content': ':blobcat:',
             'tag': [tag(url='https://relay.example/evil.png'), tag(':new:', 'https://relay.example/new.png')]}
    process_upvote(voter, False, {'id': 'https://relay.example/a/1', 'object': react}, True)
    assert _learned(scene['peer']) == {(':blobcat:', BLOB)}
    db.session.refresh(scene['post'])
    assert scene['post'].emoji_reactions[0]['url'] == BLOB


def test_a_unicode_reaction_learns_nothing(app, scene, monkeypatch):
    monkeypatch.setattr(activitypub_routes, 'announce_activity_to_followers', lambda *a, **k: None)
    voter = make_user(scene['peer'], 'voter')
    process_upvote(voter, False, {'id': f'https://{PEER}/r/2', 'type': 'EmojiReact', 'object': scene['post'].ap_id,
                                  'content': '\U0001F44D', 'tag': [tag()]}, False)
    assert Emoji.query.count() == 0


def _react(user, target, emoji):
    vote_model = PostVote if hasattr(target, 'reply_count') else PostReplyVote
    fields = {'post_id': target.id, 'author_id': target.user_id} if vote_model is PostVote else \
        {'post_reply_id': target.id, 'author_id': target.user_id}
    db.session.add(vote_model(user_id=user.id, effect=1.0, emoji=emoji, **fields))
    db.session.commit()


@pytest.mark.parametrize('on_reply', [False, True])
def test_a_reaction_shows_the_reactors_instances_image_then_ours(scene, on_reply):
    target = make_post_reply(scene['post'], scene['author']) if on_reply else scene['post']
    db.session.add_all([Emoji(instance_id=scene['peer'].id, token=':blobcat:', url=BLOB),
                        Emoji(instance_id=scene['other'].id, token=':blobcat:', url=OTHER_BLOB),
                        Emoji(instance_id=1, token=':blobcat:', url=OURS)])
    db.session.commit()
    peer_one, peer_two = make_user(scene['peer'], 'p1'), make_user(scene['peer'], 'p2')
    other_one = make_user(scene['other'], 'o1')
    third = make_user(make_instance('third.example'), 't1')
    for user, emoji in ((peer_one, ':blobcat:'), (peer_two, ':blobcat:'), (other_one, ':blobcat:'),
                        (third, ':blobcat:'), (other_one, None)):
        if emoji:
            _react(user, target, emoji)
    _react(make_user(scene['peer'], 'u1'), target, '\U0001F44D')
    target.update_reaction_cache()
    shown = {(r['token'], r['url'], r['count']) for r in target.emoji_reactions}
    assert shown == {(':blobcat:', BLOB, 2), (':blobcat:', OTHER_BLOB, 1), (':blobcat:', OURS, 1),
                     ('\U0001F44D', '', 1)}


# --- private messages ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize('fields', [{'content': '<p>hi :blobcat:</p>'},
                                    {'content': '<p>x</p>', 'source': {'content': 'hi :blobcat:'}}])
@pytest.mark.parametrize('existing', [False, True])
def test_a_private_message_is_drawn_with_the_senders_emoji(app, scene, monkeypatch, fields, existing):
    sender = make_user(scene['peer'], 'sender')
    sender.created = utcnow() - timedelta(days=2)
    recipient = make_user(None, 'recipient', local=True)
    recipient.ap_profile_id = f"{app.config['SERVER_URL']}/u/recipient".lower()
    db.session.commit()
    record_moderation(monkeypatch, 'publish_sse_event')
    if existing:
        dispatch(chat_activity(sender, to=recipient.ap_profile_id, content='<p>first</p>', id=f'https://{PEER}/pm/1'))
    dispatch(chat_activity(sender, to=recipient.ap_profile_id, id=f'https://{PEER}/pm/1', tag=[tag()], **fields))
    db.session.expire_all()
    assert BLOB in db.session.query(ChatMessage).one().body_html


# --- outgoing -----------------------------------------------------------------------------------------------------

def test_our_post_sends_one_tag_a_token_ours_first_in_any_case(scene):
    local = make_user(None, 'localauthor', local=True)
    post = make_post(scene['community'], local, ap_id=None)
    post.body = 'look :BlobCat: and :blobcat: and :' + 'a' * 30 + ':'
    db.session.add_all([Emoji(instance_id=scene['peer'].id, token=':BlobCat:', url=BLOB),
                        Emoji(instance_id=1, token=':blobcat:', url=OURS),
                        Emoji(instance_id=scene['peer'].id, token=':' + 'a' * 30 + ':', url=BLOB)])
    db.session.commit()
    emoji = [t for t in post.tags_for_activitypub() if t['type'] == 'Emoji']
    assert [(t['name'], t['icon']['url']) for t in emoji] == [(':blobcat:', OURS), (':' + 'a' * 30 + ':', BLOB)]
    reply = make_post_reply(post, local, body='hi :blobcat:')
    reply.body = 'hi :BLOBCAT:'
    assert [t['name'] for t in reply.tags_for_activitypub() if t['type'] == 'Emoji'] == [':blobcat:']


# --- Mastodon client API ------------------------------------------------------------------------------------------

def test_a_remote_status_gives_its_emoji_as_text_and_entities(app, scene):
    db.session.add_all([Emoji(instance_id=scene['peer'].id, token=':BlobCat:', url=BLOB),
                        Emoji(instance_id=1, token=':ours:', url=OURS)])
    post = scene['post']
    post.body_html = '<p>hi ' + emoji_img(':BlobCat:', BLOB) + ' :blobcat: :ours: :unknown:</p>'
    post.content_warning = 'cw :blobcat:'
    db.session.commit()
    with app.test_request_context('/'):
        entity = status(post, Page(None, [post]))
    assert 'custom-emoji' not in entity['content'] and 'hi :BlobCat: :blobcat:' in entity['content']
    assert entity['emojis'] == [{'shortcode': 'BlobCat', 'url': BLOB, 'static_url': BLOB, 'visible_in_picker': False,
                                 'category': None}]


def test_a_local_status_and_account_use_every_known_emoji(app, scene):
    local = make_user(None, 'localauthor', local=True)
    local.title = 'Me :blobcat:'
    local.about_html = '<p>' + emoji_img(':ours:', OURS) + '</p>'
    db.session.add_all([Emoji(instance_id=scene['peer'].id, token=':blobcat:', url=BLOB),
                        Emoji(instance_id=1, token=':ours:', url=OURS)])
    db.session.commit()
    forget_emoji()
    with app.test_request_context('/'):
        entity = account(local, None)
    assert entity['note'] == '<p>:ours:</p>'
    assert [e['shortcode'] for e in entity['emojis']] == ['blobcat', 'ours']


def test_a_remote_accounts_emojis_are_its_instances(app, scene):
    author = scene['author']
    author.title = ':blobcat: :ours:'
    db.session.add_all([Emoji(instance_id=scene['peer'].id, token=':blobcat:', url=BLOB),
                        Emoji(instance_id=1, token=':ours:', url=OURS)])
    db.session.commit()
    with app.test_request_context('/'):
        assert [e['url'] for e in account(author, None)['emojis']] == [BLOB]
        assert custom_emojis([None, ''], author) == []


# --- templates ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('source', [
    '{% from "_macros.html" import render_username %}{{ render_username(user) }}',
    '{% from "themes/dillo/_macros.html" import render_username %}{{ render_username(user) }}',
])
def test_the_author_line_draws_a_remote_persons_emoji(app, scene, source):
    author = scene['author']
    author.title = '<b>Cat</b> :blobcat:'
    db.session.add(Emoji(instance_id=scene['peer'].id, token=':blobcat:', url=BLOB))
    db.session.commit()
    with app.test_request_context('/'):
        html = render_template_string(source, user=author)
    assert '&lt;b&gt;Cat&lt;/b&gt; <img class="custom-emoji" alt=":blobcat:"' in html
