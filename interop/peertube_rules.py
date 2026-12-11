"""PeerTube's inbox rules, read by hand from its source, as a contract in the shape interop/rust_models.py writes
(tests/fixtures/ap_contracts/peertube.json), so tests/ap_peer_contract.py checks our documents against PeerTube as it
does against Lemmy, Mbin and Mastodon (spec 2026-12-11-federation-interop-contracts-design.md §3.4, §3.7).

    python3 -m interop.peertube_rules > tests/fixtures/ap_contracts/peertube.json

PeerTube is TypeScript, but its ActivityPub types are not checked at runtime: what it takes is what its validators
under server/core/helpers/custom-validators/activitypub/ accept, and then what each processor under
server/core/lib/activitypub/process/ does. Paths are under PeerTube's `server/core/` at tag v8.3.1 (commit 3324876);
V/ is helpers/custom-validators/activitypub/, P/ lib/activitypub/process/.

What a rule means: the inbox answers 204 to a valid request and drops each activity its validator refuses
(controllers/activitypub/inbox.ts:86, 101), so a refusal is silent; `required` is what the validator or the processor
needs. A URL is what `isActivityPubUrlValid` takes (V/misc.ts:8-27): http or https, a host with a top-level domain,
at most 2000 characters; tests/peertube_inbox.py applies that to every URL the validators check, as the shapes here
only say "a string". Rules that relate fields or need what PeerTube holds (the signer, its videos, its comments) are
in tests/peertube_inbox.py, each with its line."""
import json
import sys

VERSION = 'peertube 8.3.1'


def field(key: str, kind: str, required: bool = False, with_: str | None = None, source: str = '') -> dict:
    return {'key': key, 'aliases': [], 'type': kind, 'required': required, 'with': with_, 'flatten': False,
            'source': source}


def struct(source: str, *fields: dict) -> dict:
    return {'source': f'{VERSION} {source}', 'kind': 'struct', 'fields': list(fields), 'deny_unknown': False}


def values(source: str, *accepted: str) -> dict:
    return {'source': f'{VERSION} {source}', 'kind': 'enum', 'untagged': False,
            'variants': [{'name': value, 'value': value} for value in accepted]}


def union(source: str, *kinds: str) -> dict:
    return {'source': f'{VERSION} {source}', 'kind': 'enum', 'untagged': True,
            'variants': [{'name': kind, 'type': kind} for kind in kinds]}


# isBaseActivityValid (V/misc.ts:29-35): an exact type, an id, an actor, and `to` and `cc` absent, a URL or a list
# of URLs (V/misc.ts:37-41: null is none of these)
BASE = (field('id', 'Url', True, source='V/misc.ts:31'),
        field('actor', 'ObjectRef', True, source='V/misc.ts:32, 43-48'),
        field('to', 'Option<Vec<Url>>', False, 'one_or_many', 'V/misc.ts:33, 37-41'),
        field('cc', 'Option<Vec<Url>>', False, 'one_or_many', 'V/misc.ts:34, 37-41'))


def activity(kind: str, source: str, *fields: dict) -> dict:
    return struct(source, field('type', kind, True, source='V/activity.ts:43-67; V/misc.ts:30'), *BASE, *fields)


OBJECT = field('object', 'ObjectRef', True, source='V/misc.ts:43-48 (isObjectValid)')

TYPES = {
    'Create': activity('CreateType', 'V/activity.ts:109-121; P/process-create.ts:44-77',
                       field('object', 'CreatedObject', True, source='V/activity.ts:111-120')),
    # of what a Create may hold (V/activity.ts:112-119), a comment and a video are what we could send: a Page, an
    # Article or a Question matches no validator
    'CreatedObject': union('V/activity.ts:112-119', 'Comment', 'Video'),
    'Comment': struct(
        'V/video-comments.ts:7-28',
        field('type', 'NoteType', True, source='V/video-comments.ts:10, 51-56'),
        field('id', 'Url', True, source='V/video-comments.ts:21'),
        field('content', 'String', True, source='V/video-comments.ts:22, 38-40 (not empty)'),
        field('inReplyTo', 'Url', True, source='V/video-comments.ts:23 (one URL)'),
        field('published', 'String', True, source='V/video-comments.ts:24 (ISO 8601)'),
        field('url', 'Option<Value>', False, source='V/video-comments.ts:25, 42-49 (none: the id)'),
        field('replyApproval', 'Option<Url>', False, source='V/video-comments.ts:26'),
        field('to', 'Option<Vec<String>>', False, 'one_or_many', 'V/video-comments.ts:27; helpers/activity-pub-utils.ts:66-70'),
        field('cc', 'Option<Vec<String>>', False, 'one_or_many', 'V/video-comments.ts:27')),
    # a comment PeerTube fetches as it walks a thread to its video (lib/activitypub/video-comments.ts:234-289): the
    # same, with one author (getAPId of a list is nothing, :262)
    'FetchedComment': struct(
        'lib/activitypub/video-comments.ts:234-289',
        field('type', 'NoteType', True, source='V/video-comments.ts:51-56'),
        field('id', 'Url', True, source='V/video-comments.ts:21; lib/activitypub/video-comments.ts:256-259'),
        field('content', 'String', True, source='V/video-comments.ts:22'),
        field('inReplyTo', 'Url', True, source='V/video-comments.ts:23; lib/activitypub/video-comments.ts:284-288'),
        field('published', 'String', True, source='V/video-comments.ts:24'),
        field('attributedTo', 'Url', True, source='lib/activitypub/video-comments.ts:248-254, 262'),
        field('url', 'Option<Value>', False, source='V/video-comments.ts:25, 42-49'),
        field('to', 'Option<Vec<String>>', False, 'one_or_many', 'V/video-comments.ts:27'),
        field('cc', 'Option<Vec<String>>', False, 'one_or_many', 'V/video-comments.ts:27')),
    # what PeerTube's own videos carry; ours are proven live (interop/test_video_channel.py), so only the type is read
    'Video': struct('V/videos.ts (sanitizeAndCheckVideoTorrentObject)', field('type', 'VideoType', True),
                    field('id', 'Url', True)),
    'Update': activity('UpdateType', 'V/activity.ts:123-133; P/process-update.ts',
                       field('object', 'UpdatedObject', True, source='V/activity.ts:125-132')),
    # an actor, a video, a playlist, a cache file or player settings: no comment, so an edited comment is not taken
    'UpdatedObject': union('V/activity.ts:125-132', 'Actor', 'Video'),
    'Delete': activity('DeleteType', 'V/activity.ts:135-139; P/process-delete.ts', OBJECT),
    'Follow': activity('FollowType', 'V/activity.ts:141-144; P/process-follow.ts', OBJECT),
    'Accept': activity('AcceptType', 'V/activity.ts:146-148 (the object is not read; P/process-accept.ts:7-31)'),
    'Reject': activity('RejectType', 'V/activity.ts:150-152; P/process-reject.ts:7-29'),
    'Undo': activity('UndoType', 'V/activity.ts:154-163; P/process-undo.ts:28-61',
                     field('object', 'Undone', True, source='V/activity.ts:156-162')),
    # each a whole activity of its own (V/activity.ts:157-161), routed by its type (P/process-undo.ts:32-56)
    'Undone': union('V/activity.ts:157-161', 'UndoneFollow', 'UndoneLike', 'UndoneDislike', 'UndoneAnnounce',
                    'UndoneCreate'),
    'UndoneFollow': activity('FollowType', 'V/activity.ts:141-144; P/process-undo.ts:174-190',
                             field('object', 'Url', True, source='P/process-undo.ts:179 (used as a URL string)')),
    'UndoneLike': activity('LikeType', 'V/activity.ts:75-78', OBJECT),
    'UndoneDislike': activity('DislikeType', 'V/activity.ts:80-83', OBJECT),
    'UndoneAnnounce': activity('AnnounceType', 'V/activity.ts:85-88', OBJECT),
    'UndoneCreate': activity('CreateType', 'V/activity.ts:109-121', field('object', 'Value', True)),
    'Like': activity('LikeType', 'V/activity.ts:75-78; P/process-like.ts:28-60', OBJECT),
    'Dislike': activity('DislikeType', 'V/activity.ts:80-83; P/process-dislike.ts', OBJECT),
    'Announce': activity('AnnounceType', 'V/activity.ts:85-88; P/process-announce.ts:16-45', OBJECT),
    'Flag': activity('FlagType', 'V/activity.ts:69-73; P/process-flag.ts:30-62',
                     field('content', 'String', True, source='V/activity.ts:71; helpers/custom-validators/abuses.ts:'
                                                             '10-12 (2 to 3000 characters)'),
                     field('object', 'Vec<Url>', True, 'one', 'V/activity.ts:72 (one URL; a list of one reads as it)')),
    'ObjectRef': union('V/misc.ts:43-48', 'Url', 'IdentifiedObject'),
    'IdentifiedObject': struct('V/misc.ts:46', field('id', 'Url', True)),

    # an actor, as PeerTube fetches it (V/actor.ts:68-86; lib/activitypub/actors/shared/url-to-object.ts:18)
    'Actor': struct(
        'V/actor.ts:68-86',
        field('type', 'ActorType', True, source='V/actor.ts:27-30, 69'),
        field('id', 'Url', True, source='V/actor.ts:74'),
        field('inbox', 'Url', True, source='V/actor.ts:75'),
        field('preferredUsername', 'String', True, source='V/actor.ts:40-45, 76'),
        field('publicKey', 'PublicKey', True, source='V/actor.ts:19-25, 77-78'),
        field('endpoints', 'Option<Endpoints>', False, source='V/actor.ts:10-17, 79'),
        field('outbox', 'Option<Url>', False, source='V/actor.ts:80'),
        field('following', 'Option<Url>', False, source='V/actor.ts:81'),
        field('followers', 'Option<Url>', False, source='V/actor.ts:82'),
        field('attributedTo', 'Option<Value>', False, source='V/actor.ts:83-85; V/misc.ts:56-63'),
        field('name', 'Option<String>', False, source='lib/activitypub/actors/shared/object-to-model-attributes.ts:67'),
        field('summary', 'Option<String>', False, source='V/actor.ts:115-126'),
        field('icon', 'Option<Value>', False, source='object-to-model-attributes.ts:32-64'),
        field('image', 'Option<Value>', False, source='object-to-model-attributes.ts:32-64'),
        field('url', 'Option<Value>', False, source='V/actor.ts:133-141')),
    'Endpoints': struct('V/actor.ts:10-17', field('sharedInbox', 'Option<Url>', False)),
    'PublicKey': struct('V/actor.ts:19-25', field('id', 'Url', True), field('owner', 'Url', True),
                        field('publicKeyPem', 'String', True, source='V/actor.ts:32-38')),
    'Webfinger': struct('lib/activitypub/actors/webfinger.ts:33-54',
                        field('links', 'Vec<WebfingerLink>', True, source='lib/activitypub/actors/webfinger.ts:46')),
    'WebfingerLink': struct('lib/activitypub/actors/webfinger.ts:48-51', field('rel', 'Option<String>', False),
                            field('href', 'Option<String>', False)),
    # followers and following: totalItems is the count, and one PeerTube's model refuses fails the actor's creation
    # (lib/activitypub/actors/shared/url-to-object.ts:57-66; models/actor/actor.ts:202-210)
    'Collection': struct('lib/activitypub/actors/shared/url-to-object.ts:57-66',
                         field('totalItems', 'Option<u64>', False, source='models/actor/actor.ts:202-210')),
}
for name, accepted in {'CreateType': ['Create'], 'UpdateType': ['Update'], 'DeleteType': ['Delete'],
                       'FollowType': ['Follow'], 'AcceptType': ['Accept'], 'RejectType': ['Reject'],
                       'UndoType': ['Undo'], 'LikeType': ['Like'], 'DislikeType': ['Dislike'],
                       'AnnounceType': ['Announce'], 'FlagType': ['Flag'], 'NoteType': ['Note'],
                       'VideoType': ['Video'],
                       'ActorType': ['Person', 'Application', 'Group', 'Service', 'Organization']}.items():
    TYPES[name] = values('V/activity.ts:43-59; V/actor.ts:27; V/video-comments.ts:51-56', *accepted)


def contract() -> dict:
    return {'server': 'peertube', 'sources': ['peertube 8.3.1 (3324876), read by hand: interop/peertube_rules.py'],
            'objects': {}, 'types': TYPES}


if __name__ == '__main__':  # pragma: no cover - a command line
    json.dump(contract(), sys.stdout, indent=1)
    sys.stdout.write('\n')
