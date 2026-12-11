"""Every activity we deliver to an Mbin server is one its inbox acts on (spec
2026-12-11-federation-interop-contracts-design.md §5, for Mbin 1.11.2): the scenarios of the Lemmy test
(tests/test_ap_contract_lemmy_sent.py), driven against an Mbin server, each delivery checked by Mbin's routing and
rules (tests/mbin_inbox.py). A reference Mbin fetches must lead to the kind of actor it needs; an Add's or Remove's
target must be the collection the Group Mbin stored names (its `attributedTo`, its `featured`)."""
import pytest

from tests.mbin_inbox import mbin_inbox
from tests.test_ap_contract_lemmy_sent import SCENARIOS, SERVER, _boost, _follow_from_a_banned_lemmy_user, delivered, \
    peer_world
from tests import test_ap_contract_lemmy_sent as lemmy_sent

MBIN = 'mbin.example'
sent = lemmy_sent.sent   # the fixture capturing every signed delivery


@pytest.fixture
def world(app, db_session):
    # Mbin's Group names its moderators collection as `attributedTo` and its pinned entries as `featured`
    # (Factory/ActivityPub/GroupFactory.php:54, 71)
    return peer_world(app, MBIN, 'mbin', 'mbinbooks', '/m/mbinbooks/pinned', '/m/mbinbooks/moderators')


def our_group(app, community) -> dict:
    with app.test_client() as client:
        return client.get(f'/c/{community.name}', headers={'Accept': 'application/activity+json'}).get_json()


def readers(app, world):
    """What a reference leads to, as Mbin would find it, and which collection of a Group Mbin stored a URL is."""
    kinds = {world.bob.ap_profile_id: 'Person', world.alice.ap_profile_id: 'Person',
             world.remote.ap_profile_id: 'Group', world.local.ap_profile_id: 'Group', f'{SERVER}/actor': 'Application'}
    message = f'{SERVER}/private_message/'
    group = our_group(app, world.local)
    names = {world.moderators: 'moderators', world.featured: 'featured', group.get('featured'): 'featured'}
    if isinstance(group.get('attributedTo'), str):   # APM:717: a string is the moderators collection
        names[group['attributedTo']] = 'moderators'
    return (lambda url, path: 'ChatMessage' if str(url).startswith(message) else kinds.get(url)), names.get


A, U = 'Announce', 'Undo'
# scenario -> what Mbin does not take of it, by delivery: (the delivery's type, its object's type) -> why, each
# pinned rather than fixed (spec §5, Mbin)
NOT_TAKEN = {
    # Mbin has no Undo of a Delete: AH:251-279 routes an Undo by what it undoes, and Delete is not among them, so
    # a restored post or comment stays deleted on an Mbin server
    (U, 'Delete'): 'routes no Undo of Delete',
    # nor deletes a private message: I/DeleteHandler.php:86-97 has no branch for one
    ('Delete', 'Tombstone', 'message'): 'Mbin deletes no private message',
    # our community answers a Follow as itself; Mbin had subscribed its member at the Follow
    # (Service/MagazineManager.php:123-135) and reads no Accept from a Group (I/FollowHandler.php:80)
    ('Accept', 'Follow'): 'is a Group, not a User',
}


def _expected_problems(body) -> str | None:
    key = (body['type'], body['object'].get('type') if isinstance(body['object'], dict) else None)
    if key == ('Delete', 'Tombstone') and '/private_message/' in body['object']['id']:
        key += ('message',)
    if key == (A, U):   # an Announced Undo: what it undoes decides
        inner = body['object']['object']
        key = (U, inner.get('type') if isinstance(inner, dict) else None)
    return NOT_TAKEN.get(key)


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_mbin_can_act_on_what_we_send(app, world, sent, scenario):
    drive, expected_sequence = SCENARIOS[scenario]
    drive(world)
    resolve, collections = readers(app, world)
    bodies = delivered(sent, MBIN)
    assert [(body['type'], body['object'].get('type') if isinstance(body['object'], dict) else None)
            for body in bodies] == expected_sequence   # what is sent to Mbin is what is sent to Lemmy
    for body in bodies:
        problems = mbin_inbox(body, resolve=resolve, collections=collections)
        expected = _expected_problems(body)
        if expected is None:
            assert problems == [], f'Mbin 1.11.2 cannot act on our {body["type"]}: {problems}\n{body}'
        else:
            assert problems and all(expected in problem for problem in problems), (expected, problems, body)


def test_mbin_has_no_use_for_our_communitys_reject(app, world, sent):
    """Found and kept: our community answers a banned member's Follow with a Reject as itself, and Mbin fails a
    Reject from a Group (handleReject(User $actor), I/FollowHandler.php:88). Mbin had already subscribed its member at
    the Follow (Service/MagazineManager.php:123-135), so it shows them subscribed; we deliver them nothing."""
    _follow_from_a_banned_lemmy_user(world)
    resolve, collections = readers(app, world)
    [reject] = [body for body in delivered(sent, MBIN) if body['type'] == 'Reject']
    assert mbin_inbox(reject, resolve=resolve, collections=collections) == [
        f'$.actor: {world.local.ap_profile_id} is a Group, not a User (User)']


def test_mbin_takes_a_members_boost_but_not_its_undoing(app, world, sent):
    """A boost goes to the author's server as the member's Announce of the post's URL, which Mbin reads as an upvote
    (I/AnnounceHandler.php:54-63; Lemmy takes none, spec §5). Found and kept: taking it back is an Undo of the
    Announce, which Mbin routes and then does nothing with (I/AnnounceHandler.php:70-72), so the upvote stays."""
    _boost(world)
    resolve, collections = readers(app, world)
    announce, undo = delivered(sent, MBIN)
    assert mbin_inbox(announce, resolve=resolve, collections=collections) == []
    assert mbin_inbox(undo, resolve=resolve, collections=collections) == [
        '$: Mbin takes no Undo of an Announce (I/AnnounceHandler.php:70-72)']
