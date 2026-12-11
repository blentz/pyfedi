"""The PeerTube contract (tests/fixtures/ap_contracts/peertube.json, interop/peertube_rules.py) and its inbox routing
(tests/peertube_inbox.py) against PeerTube's own verdicts (spec 2026-12-11-federation-interop-contracts-design.md
§3.3, §3.7): what PeerTube 8.3.1 sent in the interop harness (tests/fixtures/ap_documents/peertube-8.3.1.recorded
.json) is what another PeerTube takes, so each must pass, read as the server it was sent to would be by PeerTube.
Then each rule read by hand refuses what PeerTube refuses."""
import json
from pathlib import Path

import pytest

from interop import peertube_rules
from tests.ap_peer_contract import check, contract
from tests.peertube_inbox import PeerTube, peertube_inbox, peertube_reads, thread, url_valid

RECORDING = json.loads((Path(__file__).parent / 'fixtures' / 'ap_documents' / 'peertube-8.3.1.recorded.json')
                       .read_text())
P, T = 'https://piefed.test', 'https://peertube.test'
CAROL = f'{T}/accounts/carol'


def test_the_contract_file_is_what_the_rules_write():
    """tests/fixtures/ap_contracts/peertube.json is `python3 -m interop.peertube_rules`'s output."""
    assert contract('peertube') == json.loads(json.dumps(peertube_rules.contract()))


def harness_kind(url: str) -> str | None:
    """What the harness's PieFed and PeerTube serve, as a PeerTube at the PieFed's place would hold them."""
    if url.startswith(f'{P}/c/'):
        return 'Video' if '/p/' in url else 'Group'
    if url.startswith(f'{P}/u/'):
        return 'Person'
    if url.startswith(f'{T}/videos/watch/'):
        return 'Comment' if '/comments/' in url else 'Video'
    if url.startswith(f'{T}/accounts/'):
        return 'Application' if url.endswith('/peertube') else 'Person'
    if url.startswith(f'{T}/video-channels/'):
        return 'Group'
    return None


def harness_author(url: str) -> str | None:
    return CAROL if url.startswith(f'{T}/videos/watch/') else None


STEPS = [(name, index) for name, deliveries in RECORDING['steps'].items() for index in range(len(deliveries))]


@pytest.mark.parametrize('name, index', STEPS)
def test_peertube_takes_what_peertube_sends(name, index):
    document = RECORDING['steps'][name][index]['document']
    # PeerTube answers a follow at the follower's own inbox (lib/activitypub/send/send-accept.ts)
    server = PeerTube('piefed.test', harness_kind, harness_author, personal=document['type'] == 'Accept')
    assert peertube_inbox(document, server) == [], name


def test_peertube_creates_the_actors_it_sent():
    owners = {actor['id']: actor for actor in RECORDING['actors']}
    server = PeerTube('piefed.test', harness_kind, fetch=owners.get)
    for actor in RECORDING['actors']:
        assert peertube_reads(actor, 'Actor', server, actor['id']) == [], actor['id']


# --- the rules, one by one -------------------------------------------------------------------------------------------

ALICE = 'https://piefed.example/u/alice'
VIDEO = 'https://peertube.example/videos/watch/1'
COMMENT = 'https://piefed.example/comment/1'
PUBLIC = 'https://www.w3.org/ns/activitystreams#Public'


def kinds(url: str) -> str | None:
    return {VIDEO: 'Video', 'https://peertube.example/accounts/bob': 'Person', ALICE: 'Person',
            'https://piefed.example/c/books': 'Group', 'https://peertube.example/video-channels/bobs': 'Group',
            'https://peertube.example/videos/watch/1/comments/2': 'Comment', 'https://piefed.example/post/9': 'Page',
            }.get(url)


def holding(url: str) -> str | None:
    """kinds, and the comment of ours PeerTube took."""
    return 'Comment' if url == COMMENT else kinds(url)


NOTE = {'id': COMMENT, 'type': 'Note', 'attributedTo': ALICE, 'to': [PUBLIC], 'content': '<p>hello</p>',
        'inReplyTo': VIDEO, 'published': '2026-12-01T12:00:00+00:00'}


def server(documents: dict | None = None, **changes) -> PeerTube:
    values = dict(host='peertube.example', kinds=kinds, fetch=({COMMENT: NOTE} if documents is None else documents).get,
                  authors={'https://peertube.example/videos/watch/1/comments/2': 'https://peertube.example/accounts/bob',
                           COMMENT: ALICE}.get)
    return PeerTube(**dict(values, **changes))


def create(**changes) -> dict:
    note = {key: value for key, value in dict(NOTE, **changes).items() if value is not None}
    return {'id': 'https://piefed.example/activities/create/1', 'type': 'Create', 'actor': ALICE, 'object': note,
            'to': [PUBLIC]}


@pytest.mark.parametrize('document, problem', [
    (create(), None),
    (create(type='Page'), 'matches no variant of CreatedObject'),
    (create(inReplyTo=None), '$.object: matches no variant'),
    (create(inReplyTo=[VIDEO]), '$.object: matches no variant'),
    (create(content=''), 'empty'),
    (create(published='yesterday'), 'not an ISO 8601 date'),
    (create(to=['https://piefed.example/c/books']), 'neither public nor unlisted'),
    (create(to=['as:Public']), None),
    (dict(create(), to=['as:Public']), 'a URL or a list of URLs only'),
    (dict(create(), to=None), 'a URL or a list of URLs only'),
    (dict(create(), id='urn:uuid:1'), 'not a URL PeerTube takes'),
])
def test_a_create(document, problem):
    problems = peertube_inbox(document, server())
    assert (problems == []) if problem is None else any(problem in found for found in problems), problems


def test_a_comment_is_fetched_and_walked_to_a_video():
    """VC:63-133, 234-289: PeerTube fetches the comment and walks its parents to a video it can fetch."""
    reply = dict(NOTE, id='https://piefed.example/comment/2', inReplyTo=COMMENT)
    assert thread(reply['id'], server({reply['id']: reply, COMMENT: NOTE}), '$') == []
    on_a_post = dict(NOTE, inReplyTo='https://piefed.example/post/9')
    assert thread(COMMENT, server({COMMENT: on_a_post}), '$') == [
        '$.inReplyTo: https://piefed.example/post/9 is neither a video nor a comment PeerTube can fetch '
        '(VC:63-86, 242)']
    assert 'not of the host' in thread(COMMENT, server({COMMENT: dict(NOTE, attributedTo='https://x.example/u/a')}),
                                       '$')[0]
    assert thread(COMMENT, server({COMMENT: dict(NOTE, attributedTo=[ALICE])}), '$')
    assert thread(COMMENT, server({}), '$')
    assert thread(COMMENT, server({COMMENT: {'id': COMMENT, 'type': 'Video'}}), '$') == []


def activity(kind: str, target, **extra) -> dict:
    return dict({'id': f'https://piefed.example/activities/{kind.lower()}/1', 'type': kind, 'actor': ALICE,
                 'object': target}, **extra)


@pytest.mark.parametrize('document, receiver, problem', [
    (activity('Like', VIDEO), server(), None),
    (activity('Like', 'https://peertube.example/videos/watch/1/comments/2'), server(), 'no video here'),
    (dict(activity('Like', VIDEO), actor='https://piefed.example/c/books'), server(), 'only from an account'),
    (activity('Dislike', VIDEO), server(), None),
    (activity('Undo', activity('Like', VIDEO)), server(), None),
    (activity('Undo', activity('Dislike', VIDEO)), server(), None),
    (activity('Undo', activity('Like', VIDEO, to=None)), server(), '$.object.to'),
    (activity('Undo', 'https://piefed.example/activities/like/1'), server(), 'takes no Undo of a reference'),
    (activity('Undo', activity('Delete', COMMENT)), server(), 'takes no Undo of Delete'),
    (activity('Undo', activity('Follow', 'https://peertube.example/accounts/bob')), server(), None),
    (activity('Undo', activity('Follow', {'id': 'https://peertube.example/accounts/bob'})), server(),
     'matches no variant of Undone'),
    (activity('Follow', 'https://peertube.example/video-channels/bobs'), server(), None),
    (activity('Follow', 'https://piefed.example/c/books'), server(), 'no account or channel here'),
    (activity('Accept', {'type': 'Follow'}), server(personal=True), None),
    (activity('Accept', {'type': 'Follow'}), server(), 'only at the follower\'s own inbox'),
    (activity('Reject', None), server(personal=True), None),
    (activity('Flag', VIDEO, content='spam'), server(), None),
    (activity('Flag', VIDEO, summary='spam'), server(), '$.content: missing'),
    (activity('Flag', VIDEO, content='x'), server(), 'not 2 to 3000'),
    (activity('Flag', [ALICE, VIDEO], content='spam'), server(), 'not one value or an array of one'),
    (activity('Flag', [VIDEO], content='spam'), server(), None),
    (activity('Flag', 'https://piefed.example/post/9', content='spam'), server(), 'no video, comment or account'),
    (activity('Delete', {'id': COMMENT, 'type': 'Tombstone'}), server(kinds=holding), None),
    (dict(activity('Delete', COMMENT), actor='https://piefed.example/u/carol'), server(kinds=holding), 'is not'),
    (activity('Delete', 'https://piefed.example/comment/7'), server(), 'holds no such'),
    (activity('Delete', ALICE), server(), None),
    (activity('Update', {'id': COMMENT, 'type': 'Note'}), server(), 'matches no variant of UpdatedObject'),
    (activity('Announce', VIDEO), server(), 'takes no Announce from a Person'),
    (dict(activity('Announce', VIDEO), actor='https://piefed.example/c/books'), server(), None),
    (dict(activity('Announce', 'https://piefed.example/post/9'), actor='https://piefed.example/c/books'), server(),
     'shares only videos'),
    (activity('Lock', VIDEO), server(), 'no case for a Lock'),
    (activity('Block', ALICE), server(), 'no case for a Block'),
])
def test_an_activity(document, receiver, problem):
    problems = peertube_inbox(document, receiver)
    assert (problems == []) if problem is None else any(problem in found for found in problems), problems


def test_the_signer_must_be_the_actor():
    assert peertube_inbox(create(), server(), signer='https://piefed.example/c/books')[0] == (
        f'$.actor: {ALICE} did not sign it (https://piefed.example/c/books did; P/process.ts:79-86)')


PEM = '-----BEGIN PUBLIC KEY-----\nMIIB\n-----END PUBLIC KEY-----\n'
PERSON = {'id': ALICE, 'type': 'Person', 'preferredUsername': 'alice', 'inbox': f'{ALICE}/inbox',
          'publicKey': {'id': f'{ALICE}#main-key', 'owner': ALICE, 'publicKeyPem': PEM}}
GROUP = dict(PERSON, id='https://piefed.example/c/books', type='Group', preferredUsername='books',
             inbox='https://piefed.example/c/books/inbox',
             publicKey={'id': 'https://piefed.example/c/books#main-key', 'owner': 'https://piefed.example/c/books',
                        'publicKeyPem': PEM})


@pytest.mark.parametrize('document, problem', [
    (PERSON, None),
    (dict(PERSON, preferredUsername='al ice'), 'not a PeerTube actor name'),
    (dict(PERSON, publicKey=dict(PERSON['publicKey'], owner='https://piefed.example/u/bob')), 'not the actor\'s id'),
    (dict(PERSON, publicKey=dict(PERSON['publicKey'], publicKeyPem='-----BEGIN RSA PUBLIC KEY-----')),
     'not a PEM public key'),
    (dict(PERSON, outbox='/u/alice/outbox'), 'not a URL PeerTube takes'),
    (dict(PERSON, icon={'type': 'Image', 'url': 'https://piefed.example/a.webp'}), None),
    (dict(PERSON, icon={'type': 'Image', 'url': 'https://piefed.example/a.jpeg'}), 'an image PeerTube cannot take'),
    (dict(PERSON, icon={'type': 'Image', 'url': 'https://piefed.example/a.svg', 'mediaType': 'image/svg+xml'}),
     'an image PeerTube cannot take'),
    (dict(GROUP, attributedTo=[{'type': 'Person', 'id': ALICE}]), None),
    (dict(GROUP, attributedTo='https://piefed.example/c/books/moderators'), 'no Person of the Group\'s host'),
    (GROUP, 'names no account'),
    (dict(GROUP, attributedTo=[{'type': 'Person', 'id': ALICE}], name='x' * 121), 'a channel\'s is 1 to 120'),
])
def test_an_actor(document, problem):
    served = {ALICE: PERSON, 'https://piefed.example/c/books/moderators': {'type': 'OrderedCollection'}}.get
    problems = peertube_reads(document, 'Actor', PeerTube('peertube.example', kinds, fetch=served), document['id'])
    assert (problems == []) if problem is None else any(problem in found for found in problems), problems


def test_an_actor_must_be_of_the_host_it_was_fetched_from():
    assert 'not of the host it was fetched from' in peertube_reads(PERSON, 'Actor', None,
                                                                   'https://other.example/u/alice')[0]


def test_a_webfinger_answer_needs_a_self_link():
    answer = {'links': [{'rel': 'self', 'href': ALICE}]}
    assert peertube_reads(answer, 'Webfinger') == []
    assert peertube_reads({'links': [{'rel': 'alternate', 'href': ALICE}]}, 'Webfinger')


def test_a_collection_count_must_be_a_whole_number():
    assert check({'totalItems': 3}, 'Collection', contract('peertube')) == ([], [])
    assert check({'totalItems': -1}, 'Collection', contract('peertube'))[0]


@pytest.mark.parametrize('url, valid', [
    ('https://piefed.example/u/alice', True), ('as:Public', False), ('https://localhost/x', False),
    ('ftp://piefed.example/x', False), ('https://piefed.example/' + 'x' * 2000, False), (None, False)])
def test_what_a_url_is_to_peertube(url, valid):
    assert url_valid(url) is valid


def test_every_type_the_contract_names_is_defined():
    model = contract('peertube')
    primitives = {'Url', 'String', 'Value', 'Option', 'Vec', 'u64'}
    used = set()
    for declared in model['types'].values():
        kinds_used = [f['type'] for f in declared.get('fields', [])] + [
            v['type'] for v in declared.get('variants', []) if 'type' in v] + [declared.get('type', 'Value')]
        for kind in kinds_used:
            used |= set(part for part in kind.replace('<', ',').replace('>', ',').split(',') if part)
    assert used - primitives - set(model['types']) == set()
