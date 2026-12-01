"""Modern UI P4: profile customization. The profile helpers (app/profiles.py), the actor document and the Person
`Update` a profile change sends (tasks 1-2)."""
from itertools import count
from unittest.mock import patch

import pytest

import app.shared.tasks.people as people
from app import db
from app.activitypub.person import person_document
from app.constants import VISIBILITY_FOLLOWERS
from app.models import ProfileFeature, ProfilePin, UserExtraField, UserFollower
from app import profiles
from tests.factories import make_community, make_instance, make_post, make_user

_SERIAL = count()


@pytest.fixture
def world(app, api_baseline):
    owner = make_user(None, 'owner', local=True, with_keys=True)
    far = make_instance('far.example')
    far.inbox = 'https://far.example/inbox'
    follower = make_user(far, 'farfollower')
    db.session.add(UserFollower(local_user_id=owner.id, remote_user_id=follower.id, is_inward=True, is_accepted=True))
    pending_home = make_instance('pending.example')
    pending_home.inbox = 'https://pending.example/inbox'
    pending = make_user(pending_home, 'pending')
    db.session.add(UserFollower(local_user_id=owner.id, remote_user_id=pending.id, is_inward=True, is_accepted=None))
    community = make_community('profiled')
    db.session.commit()
    return {'owner': owner, 'community': community, 'far': far}


def a_post(world, **columns):
    post = make_post(world['community'], world['owner'], f"https://test.piefed.local/post/{next(_SERIAL)}")
    for name, value in columns.items():
        setattr(post, name, value)
    db.session.commit()
    return post


class TestStyle:
    def test_defaults_and_defensive_reading(self, world):
        owner = world['owner']
        assert profiles.style_of(owner) == profiles.DEFAULT_STYLE
        owner.profile_style = {'layout': 'nonsense', 'avatar_shape': 3, 'avatar_focus': [10, 200],
                               'banner_focus': [True, 5], 'banner_alt': 7}
        assert profiles.style_of(owner) == profiles.DEFAULT_STYLE
        owner.profile_style = 'not a dict'
        assert profiles.style_of(owner) == profiles.DEFAULT_STYLE

    def test_changes_are_checked(self, world):
        owner = world['owner']
        profiles.with_style(owner, layout='grid', avatar_shape='square', avatar_focus=[20, 80], banner_alt='  a bench ')
        assert profiles.style_of(owner) == {'layout': 'grid', 'avatar_shape': 'square', 'avatar_focus': [20, 80],
                                            'banner_focus': [50, 50], 'banner_alt': 'a bench'}
        for bad in ({'layout': 'tiles'}, {'avatar_shape': 'star'}, {'avatar_focus': [101, 0]},
                    {'banner_focus': [1]}, {'banner_alt': 'x' * 501}, {'colour': 'red'}, {'banner_focus': None}):
            with pytest.raises(ValueError):
                profiles.with_style(owner, **bad)

    def test_the_viewers_override_wins(self, world):
        owner = world['owner']
        profiles.with_style(owner, layout='media')
        viewer = make_user(None, 'viewer', local=True)
        assert profiles.layout_for(owner, None) == 'media'
        assert profiles.layout_for(owner, viewer) == 'media'
        viewer.profiles_layout = 'grid'
        assert profiles.layout_for(owner, viewer) == 'grid'
        viewer.profiles_layout = 'bogus'
        assert profiles.layout_for(owner, viewer) == 'media'


class TestFields:
    @pytest.mark.parametrize('value, link', [
        ('[my shop](https://shop.example/ana)', ('https://shop.example/ana', 'my shop')),
        ('https://anaruiz.example/', ('https://anaruiz.example/', 'anaruiz.example')),
        ('Valencia', None), ('', None), (None, None), ('javascript:alert(1)', None),
        ('[x](javascript:alert(1))', None), ('https://a.example/ b', None), ('[a](https://a.example) trailing', None),
    ])
    def test_a_link_is_a_markdown_link_or_a_bare_url(self, value, link):
        assert profiles.field_link(value) == link

    def test_html_is_a_rel_me_link_or_escaped_text(self):
        assert str(profiles.field_html('<b>Valencia</b>')) == '&lt;b&gt;Valencia&lt;/b&gt;'
        assert str(profiles.field_html('[a "quote"](https://a.example/?x=1&y=2)')) == \
            '<a href="https://a.example/?x=1&amp;y=2" rel="me nofollow noopener noreferrer" target="_blank">a &#34;quote&#34;</a>'


class TestActorDocument:
    def test_fields_featured_and_a_silenced_person(self, world):
        owner = world['owner']
        owner.extra_fields.append(UserExtraField(label='Site', text='https://owner.example', position=1))
        owner.extra_fields.append(UserExtraField(label='Based in', text='Valencia', position=0))
        db.session.commit()
        document = person_document(owner)
        assert document['featured'] == f'{owner.public_url()}/featured'
        assert [field['name'] for field in document['attachment']] == ['Based in', 'Site']   # the owner's order
        assert document['attachment'][1]['value'].startswith('<a href="https://owner.example"')
        owner.ban_posts = True
        owner.about_html = '<p>hi</p>'
        db.session.commit()
        document = person_document(owner)
        assert 'attachment' not in document and 'summary' not in document

    def test_images_relative_or_absolute(self, world):
        from app.activitypub.person import _image
        assert _image('https://cdn.example/a.png', 'https://b.example') == {'type': 'Image', 'url': 'https://cdn.example/a.png'}
        assert _image('/static/a.png', 'https://b.example') == {'type': 'Image', 'url': 'https://b.example/static/a.png'}


class TestPersonUpdate:
    def sent(self, world):
        with patch.object(people, 'send_post_request') as send:
            people.update_person(send_async=False, user_id=world['owner'].id)
        return {call.args[0]: call.args[1] for call in send.call_args_list}

    def test_an_update_goes_to_accepted_followers_instances(self, world):
        sent = self.sent(world)
        assert set(sent) == {'https://far.example/inbox'}   # a pending follower's instance gets nothing
        update = sent['https://far.example/inbox']
        assert update['type'] == 'Update' and update['actor'] == world['owner'].public_url()
        assert update['object']['id'] == world['owner'].public_url() and '@context' not in update['object']
        assert update['object']['updated'] and update['cc'] == [world['owner'].followers_url()]
        assert '/activities/update/' in update['id']

    @pytest.mark.parametrize('state', ['deleted', 'banned', 'remote', 'keyless', 'gone'])
    def test_nothing_is_sent_for_an_account_that_does_not_federate(self, world, state):
        owner = world['owner']
        if state == 'gone':
            with patch.object(people, 'send_post_request') as send:
                people.update_person(send_async=False, user_id=999999)
            assert not send.called
            return
        if state == 'remote':
            owner.ap_id = 'https://elsewhere.example/u/owner'
        elif state == 'keyless':
            owner.private_key = None
        else:
            setattr(owner, state, True)
        db.session.commit()
        assert self.sent(world) == {}

    def test_an_offline_or_refused_instance_is_skipped(self, world):
        with patch.object(people, 'refused_outbound', return_value=True):
            assert self.sent(world) == {}
        world['far'].inbox = None
        db.session.commit()
        assert self.sent(world) == {}

    def test_a_failure_rolls_back_and_raises(self, world):
        with patch.object(people, 'person_update', side_effect=RuntimeError('boom')), pytest.raises(RuntimeError):
            people.update_person(send_async=False, user_id=world['owner'].id)

    def test_federate_profile_queues_for_a_local_person_only(self, world):
        with patch('app.shared.tasks.task_selector') as select:
            profiles.federate_profile(world['owner'])
            remote = make_user(world['far'], 'someoneelse')
            profiles.federate_profile(remote)
        assert [call.kwargs for call in select.call_args_list] == [{'user_id': world['owner'].id}]


class TestPins:
    def test_what_may_be_pinned(self, world):
        owner = world['owner']
        assert profiles.pinnable(a_post(world), owner)
        assert not profiles.pinnable(None, owner)
        assert not profiles.pinnable(a_post(world, deleted=True), owner)
        assert not profiles.pinnable(a_post(world, status=0), owner)
        assert not profiles.pinnable(a_post(world, visibility=VISIBILITY_FOLLOWERS), owner)
        assert not profiles.pinnable(a_post(world, local_only=True), owner)
        other = make_user(None, 'other', local=True)
        assert not profiles.pinnable(a_post(world, user_id=other.id), owner)
        world['community'].private = True
        db.session.commit()
        assert not profiles.pinnable(a_post(world), owner)

    def test_pins_shown_to_a_viewer_in_order(self, world):
        owner = world['owner']
        first, second, hidden = a_post(world), a_post(world), a_post(world)
        for position, post in enumerate((second, first, hidden)):
            db.session.add(ProfilePin(user_id=owner.id, post_id=post.id, position=position))
        hidden.visibility = VISIBILITY_FOLLOWERS   # made followers-only after it was pinned
        db.session.commit()
        assert profiles.pinned_posts_for(owner, None) == [second, first]
        assert profiles.pinned_posts_for(owner, owner) == [second, first, hidden]

    def test_move(self, world):
        class Row:
            def __init__(self, id):
                self.id, self.position = id, 0
        rows = [Row(1), Row(2), Row(3)]
        assert profiles.move(rows, 3, -1) and [r.id for r in rows] == [1, 3, 2] and [r.position for r in rows] == [0, 1, 2]
        assert not profiles.move(rows, 1, -1) and not profiles.move(rows, 2, 1) and not profiles.move(rows, 9, 1)


class TestFeatures:
    def test_shown_items_leave_out_what_the_viewer_may_not_see(self, world, app):
        from app.models import Feed
        owner = world['owner']
        post, hidden_post = a_post(world), a_post(world, visibility=VISIBILITY_FOLLOWERS)
        private = make_community('secret')
        private.private = True
        feed = Feed(user_id=owner.id, title='Mine', name='mine', machine_name='mine', public=True, is_instance_feed=False)
        db.session.add(feed)
        db.session.commit()
        items = [('heading', None, None, 'Favourites'), ('post', post.id, None, None), ('post', hidden_post.id, None, None),
                 ('post', 999999, None, None), ('community', world['community'].id, None, None),
                 ('community', private.id, None, None), ('feed', feed.id, None, None), ('feed', 999999, None, None),
                 ('link', None, 'https://shop.example', 'Shop'), ('link', None, 'javascript:x', 'Bad'),
                 ('heading', None, None, 'Empty'), ('mystery', 1, None, None)]
        for position, (kind, target, url, title) in enumerate(items):
            db.session.add(ProfileFeature(user_id=owner.id, position=position, kind=kind, target_id=target, url=url,
                                          title=title))
        db.session.commit()
        with app.test_request_context('/'):
            shown = profiles.features_for(owner, None)
        assert [entry['kind'] for entry in shown] == ['heading', 'post', 'community', 'feed', 'link']   # no private community
        assert shown[1]['post'] == post and shown[4]['url'] == 'https://shop.example'
