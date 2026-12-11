"""What an Mbin server fetches from us, it can read (spec 2026-12-11-federation-interop-contracts-design.md §4, for
Mbin 1.11.2; rules in tests/mbin_inbox.py and tests/fixtures/ap_contracts/mbin.json).

Mbin signs every fetch with its instance key (Service/ActivityPub/ApHttpClient.php:678-714), so each document is
fetched signed, with secure mode off and on. What it fetches:
- a person, when an activity names one it does not hold, and the WebFinger answer for them on the actor's own host:
  creating a user takes the handle `preferredUsername@host` (APM:321-336, 348-354), and WebFinger answering
  2xx with a `subject` and `links` (Webfinger/WebFinger.php:40-95);
- our instance actor, which Mbin stores as a user of type Application (Entity/User.php:89-98);
- a community, and the collections its Group names: `attributedTo` (the moderators, read inline: strings only,
  APM:787-854), `featured` (APM:859-945) and `followers` (`totalItems`, APM:481-490, 729-739);
- a post or comment it does not hold, fetched when a reply, a vote or a boost names it (ChainActivityHandler.php:
  58-150), read as a Create's object would be."""
from types import SimpleNamespace

import pytest

from app import db
from app.models import Site
from tests.ap_peer_contract import check, contract
from tests.factories import make_community, make_community_member, make_instance, make_post, make_post_reply, \
    make_user
from tests.mbin_inbox import created, mbin_reads
from tests.test_actor_profiles import seed_actors
from tests.test_ap_contract_lemmy_served import SERVER, _get

FORMS = ['open', 'secure']


@pytest.fixture
def world(app, db_session):
    seed_actors()
    alice = make_user(None, 'alice', local=True, with_keys=True)
    bob = make_user(None, 'bob', local=True, with_keys=True)
    for user in (alice, bob):
        user.ap_profile_id = user.ap_public_url = f'{SERVER}/u/{user.user_name}'
    community = make_community(name='books')
    community.public_key, community.private_key = alice.public_key, alice.private_key
    make_community_member(alice, community, is_moderator=True)
    post = make_post(community, alice, None, title='a post')
    post.ap_id = f'{SERVER}/post/{post.id}'
    reply = make_post_reply(post, bob)
    reply.ap_id = f'{SERVER}/comment/{reply.id}'
    mbin = make_instance('mbin.example')
    mbin.software = 'mbin'
    signer = make_user(mbin, 'dave', with_keys=True)
    db.session.commit()
    return SimpleNamespace(post=post, reply=reply, signer=signer)


def _fetch(app, path: str, form: str, signer) -> dict:
    db.session.get(Site, 1).require_signed_fetch = form == 'secure'
    db.session.commit()
    response = _get(app, path, signer)
    assert response.status_code == 200, (path, form, response.get_data(as_text=True)[:300])
    return response.get_json()


@pytest.mark.parametrize('form', FORMS)
@pytest.mark.parametrize('path, kind', [('/u/alice', 'Person'), ('/actor', 'Person'), ('/c/books', 'Group')])
def test_mbin_stores_our_actors(app, world, path, kind, form):
    document = _fetch(app, path, form, world.signer)
    assert mbin_reads(document, kind) == []


@pytest.mark.parametrize('form', FORMS)
def test_mbin_finds_a_person_by_webfinger_on_their_host(app, world, form):
    """APM:353-354, 321-336: `preferredUsername` at the host of the actor's id, asked as `acct:`."""
    person = _fetch(app, '/u/alice', form, world.signer)
    host = SERVER.removeprefix('https://')
    answer = _fetch(app, f'/.well-known/webfinger?resource=acct:{person["preferredUsername"]}@{host}', form,
                    world.signer)
    assert mbin_reads(answer, 'Webfinger') == []
    assert answer['subject'] == f'acct:alice@{host}'


@pytest.mark.parametrize('form', FORMS)
def test_mbin_reads_our_communitys_collections(app, world, form):
    group = _fetch(app, '/c/books', form, world.signer)
    assert isinstance(group['attributedTo'], str), 'Mbin finds the moderators by attributedTo (APM:717)'
    moderators = _fetch(app, group['attributedTo'].removeprefix(SERVER), form, world.signer)
    items = moderators.get('orderedItems', moderators.get('items'))
    assert check(moderators, 'Collection', contract('mbin')) == ([], [])
    # only strings count (APM:819-838): an empty list would take every moderator away
    assert items and all(isinstance(item, str) for item in items), items
    assert f'{SERVER}/u/alice' in items
    featured = _fetch(app, group['featured'].removeprefix(SERVER), form, world.signer)
    assert check(featured, 'Collection', contract('mbin')) == ([], [])
    followers = _fetch(app, group['followers'].removeprefix(SERVER), form, world.signer)
    assert isinstance(followers.get('totalItems'), int)   # APM:733


@pytest.mark.parametrize('form', FORMS)
@pytest.mark.parametrize('which', ['post', 'reply'])
def test_mbin_reads_a_post_or_comment_it_fetches(app, world, which, form):
    content = getattr(world, which)
    document = _fetch(app, content.ap_id.removeprefix(SERVER), form, world.signer)
    refusals, losses = check(document, 'CreatedObject', contract('mbin'))
    assert refusals + losses + created(document, '$', None) == []
