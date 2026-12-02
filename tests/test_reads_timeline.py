"""Microblog mode's timelines (modern UI plan P2 task 2): app/reads/timeline.py.

Each source and its filters: who the viewer follows, visibility, blocks, mutes, the lens (microblogs communities only,
Group posts only as boosts), paging across equal times, folding a page's replies, quiet friends, self-threads, and a
reply's ancestors."""
from datetime import timedelta

import pytest

from app import db
from app.constants import COMMUNITY_KIND_MICROBLOGS, POST_STATUS_REVIEWING, VISIBILITY_FOLLOWERS
from app.models import PostBoost, UserMute, utcnow
from app.reads import timeline
from tests.factories import (make_community, make_community_member, make_follow, make_instance, make_post,
                             make_post_reply, make_user, make_user_block)

pytestmark = pytest.mark.usefixtures('site')


@pytest.fixture
def world(app, db_session):
    local = make_instance('test.piefed.local', software='piefed')
    remote = make_instance('remote.example', software='mastodon')
    make_user(local, 'founder', local=True)
    viewer = make_user(local, 'viewer', local=True)
    friend = make_user(remote, 'friend')
    neighbour = make_user(local, 'neighbour', local=True)
    stranger = make_user(remote, 'stranger')
    microblogs = make_community('microblogs', kind=COMMUNITY_KIND_MICROBLOGS)
    group = make_community('woodworking')
    for person in (viewer, friend, neighbour, stranger):
        make_community_member(person, microblogs)
        make_community_member(person, group)
    make_follow(viewer, friend)
    make_follow(viewer, neighbour)
    counter = iter(range(1, 1000))

    def note(author, minutes_ago, community=None, **columns):
        post = make_post(community or microblogs, author, f'https://{author.ap_domain or "test.piefed.local"}/p/{next(counter)}',
                         title='', microblog=community is None)
        post.posted_at = utcnow() - timedelta(minutes=minutes_ago)
        for name, value in columns.items():
            setattr(post, name, value)
        db.session.commit()
        return post

    return {'viewer': viewer, 'friend': friend, 'neighbour': neighbour, 'stranger': stranger,
            'microblogs': microblogs, 'group': group, 'note': note}


def ids(result):
    return [(entry.kind, entry.post.id) for entry in result.entries]


def boost(person, post, minutes_ago):
    row = PostBoost(user_id=person.id, post_id=post.id, created_at=utcnow() - timedelta(minutes=minutes_ago))
    db.session.add(row)
    db.session.commit()
    return row


class TestFollowing:
    def test_followed_peoples_and_own_microblog_posts_newest_first(self, world):
        note = world['note']
        mine = note(world['viewer'], 1)
        theirs = note(world['friend'], 5)
        neighbours = note(world['neighbour'], 3)
        note(world['stranger'], 2)   # not followed
        note(world['friend'], 4, community=world['group'])   # a Group post: not in the lens
        result = timeline.following(world['viewer'])
        assert ids(result) == [('post', mine.id), ('post', neighbours.id), ('post', theirs.id)]
        assert result.older is None

    def test_a_followers_only_post_reaches_followers_only(self, world):
        hidden = world['note'](world['stranger'], 1, visibility=VISIBILITY_FOLLOWERS)
        shown = world['note'](world['friend'], 2, visibility=VISIBILITY_FOLLOWERS)
        assert ids(timeline.following(world['viewer'])) == [('post', shown.id)]
        assert hidden.id not in [e.post.id for e in timeline.federated(world['viewer']).entries]

    def test_a_pending_follow_is_no_follow(self, world):
        pending = make_user(world['stranger'].instance, 'pending')
        make_follow(world['viewer'], pending, is_accepted=None)
        world['note'](pending, 1)
        assert timeline.following(world['viewer']).entries == []

    def test_a_boost_of_a_group_post_shows_as_a_boost_at_the_boost_time(self, world):
        note = world['note']
        group_post = note(world['stranger'], 60, community=world['group'])
        recent = note(world['friend'], 10)
        row = boost(world['friend'], group_post, 5)
        result = timeline.following(world['viewer'])
        assert ids(result) == [('boost', group_post.id), ('post', recent.id)]
        entry = result.entries[0]
        assert entry.booster.id == world['friend'].id and entry.row_id == row.id

    def test_boosts_by_strangers_blocked_or_muted_people_are_left_out(self, world):
        group_post = world['note'](world['stranger'], 60, community=world['group'])
        boost(world['stranger'], group_post, 5)
        assert timeline.following(world['viewer']).entries == []
        boost(world['friend'], group_post, 4)
        make_user_block(world['viewer'], world['friend'])
        assert timeline.following(world['viewer']).entries == []

    def test_a_muted_person_leaves_the_timeline(self, world):
        world['note'](world['friend'], 1)
        reply_host = world['note'](world['stranger'], 9)
        make_post_reply(reply_host, world['friend'], 'hi')
        boost(world['friend'], world['note'](world['stranger'], 60, community=world['group']), 5)
        db.session.add(UserMute(muter_id=world['viewer'].id, muted_id=world['friend'].id))
        db.session.commit()
        assert timeline.following(world['viewer']).entries == []

    def test_a_boost_of_a_post_by_a_blocked_author_is_left_out(self, world):
        group_post = world['note'](world['stranger'], 60, community=world['group'])
        boost(world['friend'], group_post, 5)
        make_user_block(world['viewer'], world['stranger'])
        assert timeline.following(world['viewer']).entries == []

    def test_replies_fold_into_one_conversation_entry(self, world):
        world['neighbour'].microblog_feed = 'all'   # a local person's replies reach timelines when their feed carries them
        note = world['note']
        root = note(world['stranger'], 60)
        first = make_post_reply(root, world['friend'], 'one')
        second = make_post_reply(root, world['neighbour'], 'two')
        first.posted_at = utcnow() - timedelta(minutes=10)
        second.posted_at = utcnow() - timedelta(minutes=5)
        group_post = note(world['stranger'], 60, community=world['group'])
        make_post_reply(group_post, world['friend'], 'not in the lens')
        db.session.commit()
        result = timeline.following(world['viewer'])
        assert ids(result) == [('reply', root.id)]
        entry = result.entries[0]
        assert entry.reply.id == second.id and entry.more == [first]

    @pytest.mark.parametrize('root_state', ['followers_only', 'deleted', 'blocked_author', 'reviewing'])
    def test_a_reply_never_shows_a_root_the_viewer_may_not_see(self, world, root_state):
        """Security review, 2026-11-30: the conversation entry shows its root, so the root must pass the viewer's
        listing, not only the reply."""
        root = world['note'](world['stranger'], 60)
        make_post_reply(root, world['friend'], 'replying to something you may not see')
        assert ids(timeline.following(world['viewer'])) == [('reply', root.id)]   # visible, it shows
        if root_state == 'followers_only':
            root.visibility = VISIBILITY_FOLLOWERS
        elif root_state == 'deleted':
            root.deleted = True
        elif root_state == 'reviewing':
            root.status = 0
        else:
            make_user_block(world['viewer'], world['stranger'])
        db.session.commit()
        assert timeline.following(world['viewer']).entries == []

    def test_without_a_microblogs_community_there_are_no_conversations(self, world):
        root = world['note'](world['stranger'], 60)
        make_post_reply(root, world['friend'], 'hi')
        world['microblogs'].kind = 'normal'
        db.session.commit()
        assert timeline.following(world['viewer']).entries == []

    def test_a_local_persons_replies_follow_their_feed_setting(self, world):
        root = world['note'](world['stranger'], 60)
        make_post_reply(root, world['neighbour'], 'their feed carries microblog posts only')
        assert timeline.following(world['viewer']).entries == []
        world['neighbour'].microblog_feed = 'all'
        db.session.commit()
        assert ids(timeline.following(world['viewer'])) == [('reply', root.id)]

    def test_a_post_on_the_page_takes_its_replies(self, world):
        world['neighbour'].microblog_feed = 'all'
        root = world['note'](world['friend'], 20)
        reply = make_post_reply(root, world['neighbour'], 'hi')
        result = timeline.following(world['viewer'])
        assert ids(result) == [('post', root.id)] and result.entries[0].more == [reply]

    def test_paging_is_exact_across_equal_times(self, world):
        note = world['note']
        posts = [note(world['friend'], 5) for _ in range(5)]
        same = posts[0].posted_at
        for post in posts:
            post.posted_at = same
        db.session.commit()
        first = timeline.following(world['viewer'], limit=2)
        assert len(first.entries) == 2 and first.older == first.entries[-1].cursor
        second = timeline.following(world['viewer'], before=timeline.parse_cursor(first.older), limit=2)
        third = timeline.following(world['viewer'], before=timeline.parse_cursor(second.older), limit=2)
        seen = [e.post.id for page in (first, second, third) for e in page.entries]
        assert seen == sorted((p.id for p in posts), reverse=True) and third.older is None

    def test_paging_across_kinds(self, world):
        note = world['note']
        post = note(world['friend'], 5)
        group_post = note(world['stranger'], 60, community=world['group'])
        boost(world['friend'], group_post, 5).created_at = post.posted_at
        root = note(world['stranger'], 60)
        reply = make_post_reply(root, world['friend'], 'hi')
        reply.posted_at = post.posted_at
        db.session.commit()
        first = timeline.following(world['viewer'], limit=1)
        assert ids(first) == [('boost', group_post.id)]
        second = timeline.following(world['viewer'], before=timeline.parse_cursor(first.older), limit=1)
        assert ids(second) == [('reply', root.id)]
        third = timeline.following(world['viewer'], before=timeline.parse_cursor(second.older), limit=1)
        assert ids(third) == [('post', post.id)] and third.older is None


class TestCursor:
    @pytest.mark.parametrize('raw', [None, '', 'x', '1.2', '1.2.3.4', '-1.0.1', '1.9.1', '1.0.0', '1.0.2147483648',
                                     '٣.0.1', '1e5.0.1', str(2 ** 63) + '.0.1', '1' * 25 + '.0.1'])
    def test_anything_else_is_the_newest_page(self, raw):
        assert timeline.parse_cursor(raw) is None

    def test_a_cursor_round_trips(self, world):
        post = world['note'](world['friend'], 3)
        entry = timeline.Entry('post', post.posted_at, post.id, post)
        assert timeline.parse_cursor(entry.cursor) == (post.posted_at, 0, post.id)


class TestPublic:
    def test_local_is_this_sites_people_and_federated_everyone(self, world):
        note = world['note']
        neighbours = note(world['neighbour'], 1)
        strangers = note(world['stranger'], 2)
        note(world['stranger'], 3, community=world['group'])
        assert ids(timeline.local(world['viewer'])) == [('post', neighbours.id)]
        assert ids(timeline.federated(world['viewer'])) == [('post', neighbours.id), ('post', strangers.id)]
        assert ids(timeline.federated(None)) == [('post', neighbours.id), ('post', strangers.id)]

    def test_a_muted_person_leaves_them(self, world):
        world['note'](world['stranger'], 2)
        db.session.add(UserMute(muter_id=world['viewer'].id, muted_id=world['stranger'].id))
        db.session.commit()
        assert timeline.federated(world['viewer']).entries == []

    def test_no_microblogs_community_is_an_empty_timeline(self, world):
        world['microblogs'].kind = 'normal'
        db.session.commit()
        assert timeline.federated(None).entries == [] and timeline.federated(None).older is None

    def test_paging(self, world):
        posts = [world['note'](world['stranger'], minutes) for minutes in (1, 2, 3)]
        first = timeline.federated(None, limit=2)
        assert ids(first) == [('post', posts[0].id), ('post', posts[1].id)]
        assert ids(timeline.federated(None, before=timeline.parse_cursor(first.older), limit=2)) == [('post', posts[2].id)]


class TestQuietFriends:
    def test_people_who_post_now_and_then_newest_first(self, world):
        note = world['note']
        for minutes in (1, 2, 3, 4):   # four this month: not quiet
            note(world['neighbour'], minutes)
        note(world['friend'], 60 * 24 * 10)
        latest = note(world['friend'], 60 * 24 * 3)
        assert timeline.quiet_friends(world['viewer']) == [(world['friend'], latest)]

    def test_someone_who_left_long_ago_is_not_a_quiet_friend(self, world):
        world['note'](world['friend'], 60 * 24 * 365)
        assert timeline.quiet_friends(world['viewer']) == []

    def test_following_nobody(self, world):
        assert timeline.quiet_friends(world['stranger']) == []

    def test_at_most_shown(self, world):
        world['note'](world['friend'], 60)
        world['note'](world['neighbour'], 30)
        assert [person.id for person, _ in timeline.quiet_friends(world['viewer'], shown=1)] == [world['neighbour'].id]


class TestThreads:
    def test_a_self_thread_counts_the_authors_chain(self, world):
        post = world['note'](world['friend'], 30)
        other = world['note'](world['neighbour'], 30)
        first = make_post_reply(post, world['friend'], '2/')
        second = make_post_reply(post, world['friend'], '3/')
        second.parent_id = first.id
        second.depth = 1
        make_post_reply(post, world['stranger'], 'a reply')
        stray = make_post_reply(post, world['friend'], 'a second top-level reply')
        stray.depth = 0
        make_post_reply(other, world['stranger'], 'someone else')
        db.session.commit()
        assert timeline.thread_lengths([post, other]) == {post.id: 3}
        assert timeline.thread_lengths([]) == {}


class TestAncestors:
    def chain(self, world):
        post = world['note'](world['stranger'], 30)
        top = make_post_reply(post, world['friend'], 'top')
        middle = make_post_reply(post, world['neighbour'], 'middle')
        leaf = make_post_reply(post, world['stranger'], 'leaf')
        middle.parent_id, middle.path, middle.depth = top.id, [0, top.id, middle.id], 1
        leaf.parent_id, leaf.path, leaf.depth = middle.id, [0, top.id, middle.id, leaf.id], 2
        top.path = [0, top.id]
        db.session.commit()
        return top, middle, leaf

    def test_from_the_path(self, world):
        top, middle, leaf = self.chain(world)
        assert timeline.reply_ancestors(leaf, world['viewer'].id) == [top, middle]
        assert timeline.reply_ancestors(top, world['viewer'].id) == []

    def test_a_broken_path_walks_the_parents(self, world):
        top, middle, leaf = self.chain(world)
        leaf.path = [0, 999999, leaf.id]
        db.session.commit()
        assert timeline.reply_ancestors(leaf, world['viewer'].id) == [top, middle]
        leaf.path = None
        middle.parent_id = 888888   # a parent nobody holds ends the walk
        db.session.commit()
        assert timeline.reply_ancestors(leaf, world['viewer'].id) == [middle]

    def test_a_loop_ends(self, world):
        top, middle, leaf = self.chain(world)
        leaf.path, top.parent_id = None, leaf.id
        db.session.commit()
        assert len(timeline.reply_ancestors(leaf, world['viewer'].id)) == 3

    def test_one_the_viewer_may_not_see_is_left_out(self, world):
        top, middle, leaf = self.chain(world)
        middle.visibility, middle.user_id = VISIBILITY_FOLLOWERS, world['stranger'].id   # someone the viewer does not follow
        db.session.commit()
        assert timeline.reply_ancestors(leaf, world['viewer'].id) == [top]


class TestSecurityReview:
    """The P2 security review's findings 4, 5, 6 and 8 (2026-11-30)."""

    def test_a_thread_counts_only_what_the_viewer_may_see(self, world):
        post = world['note'](world['stranger'], 30)
        open_reply = make_post_reply(post, world['stranger'], '2/')
        hidden = make_post_reply(post, world['stranger'], '3/')
        hidden.parent_id, hidden.depth, hidden.visibility = open_reply.id, 1, VISIBILITY_FOLLOWERS
        db.session.commit()
        assert timeline.thread_lengths([post], world['viewer'].id) == {post.id: 2}   # not 3: the viewer does not follow
        make_follow(world['viewer'], world['stranger'])
        assert timeline.thread_lengths([post], world['viewer'].id) == {post.id: 3}
        hidden.visibility, hidden.local_only = 'public', True
        db.session.commit()
        assert timeline.thread_lengths([post], None) == {post.id: 2}   # this-server-only: not for a visitor

    def test_a_thread_reads_a_bounded_number_of_rows(self, world, monkeypatch):
        monkeypatch.setattr(timeline, 'THREAD_ROWS', 2)
        post = world['note'](world['stranger'], 30)
        parent = None
        for number in range(5):
            reply = make_post_reply(post, world['stranger'], f'{number}/')
            if parent:
                reply.parent_id, reply.depth = parent.id, number
            parent = reply
        db.session.commit()
        assert timeline.thread_lengths([post], None) == {post.id: 3}

    def test_ancestors_leave_out_whom_the_viewer_blocked(self, world):
        top, middle, leaf = TestAncestors().chain(world)
        make_user_block(world['viewer'], world['neighbour'])   # middle's author
        assert timeline.reply_ancestors(leaf, world['viewer'].id) == [top]

    def test_a_muted_authors_post_does_not_come_back_as_a_boost(self, world):
        group_post = world['note'](world['stranger'], 60, community=world['group'])
        boost(world['friend'], group_post, 5)
        db.session.add(UserMute(muter_id=world['viewer'].id, muted_id=world['stranger'].id))
        db.session.commit()
        assert timeline.following(world['viewer']).entries == []

    def test_a_blocked_person_followed_still_leaves_the_timeline_and_the_lane(self, world):
        world['note'](world['friend'], 60 * 24 * 3)
        make_user_block(world['viewer'], world['friend'])
        assert timeline.following(world['viewer']).entries == []
        assert timeline.quiet_friends(world['viewer']) == []

    def test_a_boost_of_a_post_in_a_banned_community_is_left_out(self, world):
        group_post = world['note'](world['stranger'], 60, community=world['group'])
        boost(world['friend'], group_post, 5)
        world['group'].banned = True
        db.session.commit()
        assert timeline.following(world['viewer']).entries == []


class TestLive:
    """timeline.live: the posts a Live fragment found (app.community.live, app.main.routes) that a tab's page would
    list, so what arrives live meets every rule the page does (Microblog mode Live, spec 2026-11-29 modern UI §4.2)."""

    def test_following_keeps_what_its_page_lists(self, world):
        note = world['note']
        mine = note(world['viewer'], 3)
        theirs = note(world['friend'], 1)
        others = [note(world['stranger'], 2),                                   # not followed
                  note(world['friend'], 2, community=world['group']),          # a Group post: not in the lens
                  note(world['friend'], 2, site_hidden_at=utcnow()),           # hidden from every read
                  note(world['friend'], 2, status=POST_STATUS_REVIEWING),      # not published
                  note(world['friend'], 2, deleted=True)]
        found = timeline.live(world['viewer'], 'following', [mine.id, theirs.id] + [post.id for post in others])
        assert [(entry.kind, entry.post.id) for entry in found] == [('post', theirs.id), ('post', mine.id)]
        assert found[0].row_id == theirs.id and found[0].at == theirs.posted_at

    def test_only_the_posts_asked_about(self, world):
        asked = world['note'](world['friend'], 2)
        world['note'](world['friend'], 1)
        assert [entry.post.id for entry in timeline.live(world['viewer'], 'following', [asked.id])] == [asked.id]
        assert timeline.live(world['viewer'], 'following', []) == []

    def test_a_blocked_or_muted_author_never_arrives(self, world):
        blocked = world['note'](world['friend'], 1)
        muted = world['note'](world['neighbour'], 1)
        stranger = world['note'](world['stranger'], 1)
        make_user_block(world['viewer'], world['friend'])
        make_user_block(world['viewer'], world['stranger'])
        db.session.add(UserMute(muter_id=world['viewer'].id, muted_id=world['neighbour'].id))
        db.session.commit()
        for tab in ('following', 'local', 'federated'):
            assert timeline.live(world['viewer'], tab, [blocked.id, muted.id, stranger.id]) == [], tab

    def test_local_is_this_sites_people_and_federated_everyone(self, world):
        note = world['note']
        neighbours = note(world['neighbour'], 2)
        strangers = note(world['stranger'], 1)
        group = note(world['stranger'], 1, community=world['group'])
        hidden = note(world['neighbour'], 1, site_hidden_at=utcnow())
        unpublished = note(world['neighbour'], 1, status=POST_STATUS_REVIEWING)
        asked = [neighbours.id, strangers.id, group.id, hidden.id, unpublished.id]
        assert [entry.post.id for entry in timeline.live(world['viewer'], 'local', asked)] == [neighbours.id]
        assert [entry.post.id for entry in timeline.live(world['viewer'], 'federated', asked)] == \
            [strangers.id, neighbours.id]

    def test_a_followers_only_post_arrives_only_where_its_page_shows_it(self, world):
        shown = world['note'](world['friend'], 1, visibility=VISIBILITY_FOLLOWERS)
        hidden = world['note'](world['stranger'], 1, visibility=VISIBILITY_FOLLOWERS)
        assert [entry.post.id for entry in timeline.live(world['viewer'], 'following', [shown.id, hidden.id])] == \
            [shown.id]
        assert hidden.id not in [entry.post.id for entry in timeline.live(world['viewer'], 'federated', [hidden.id])]

    def test_no_microblogs_community_is_nothing(self, world):
        post = world['note'](world['stranger'], 1)
        world['microblogs'].kind = 'normal'
        db.session.commit()
        assert timeline.live(world['viewer'], 'federated', [post.id]) == []
