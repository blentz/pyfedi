"""Mastodon's inbox rules, read by hand from its source, as a contract in the shape interop/rust_models.py writes
(tests/fixtures/ap_contracts/mastodon.json), so tests/ap_peer_contract.py checks our documents against Mastodon as it
does against Lemmy and Mbin (spec 2026-12-11-federation-interop-contracts-design.md §3.4, §3.6).

    python3 -m interop.mastodon_rules > tests/fixtures/ap_contracts/mastodon.json

Mastodon is Ruby: nothing declares the shapes it reads, so each rule names the line it was read from. Paths are under
Mastodon's tree at tag v4.5.19 (commit ad0c9ce); A is app/lib/activitypub/activity.rb, act/ the activity handlers
beside it, PCS app/services/activitypub/process_collection_service.rb, JLD app/helpers/json_ld_helper.rb, SP
app/lib/activitypub/parser/status_parser.rb, PAS app/services/activitypub/process_account_service.rb.

What a rule means: the inbox answers 202 before it reads anything (app/controllers/activitypub/inboxes_controller.rb:
14-15), so a refusal is silent; a rule is `required` where, without the field or with another shape, the handler
returns, rejects the payload (`reject_payload!`) or raises. Mastodon reads keys literally (no JSON-LD expansion
unless an LD signature is present, PCS:14-23). `value_or_id` (JLD:67-69) takes a string or an object's `id`: that is
`ObjectRef` here. `as_array` takes one value or a list: `one_or_many`. A field Mastodon reads and drops when its shape
is wrong, keeping the rest, is `skip_error`: a loss, not a refusal (an avatar it cannot read, an attachment with no
`url`). Rules that relate fields or need what Mastodon holds (the signer, its own accounts and statuses, the
followers it has) are in tests/mastodon_inbox.py, each with its line."""
import json
import sys

VERSION = 'mastodon 4.5.19'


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


def newtype(source: str, kind: str) -> dict:
    return {'source': f'{VERSION} {source}', 'kind': 'newtype', 'type': kind}


AUDIENCE = 'Option<Vec<ObjectRef>>'   # SP:169-175 (as_array, value_or_id)
TO = field('to', AUDIENCE, False, 'one_or_many', 'SP:101-111, 169-175')
CC = field('cc', AUDIENCE, False, 'one_or_many', 'SP:101-111, 169-175')
ACTOR = field('actor', 'Option<ObjectRef>', False, source='PCS:25, 51-53 (when present, the signer)')
ID = field('id', 'Option<String>', False, source='A:191 (logging; a handler stores it where it keeps one)')


def activity(kind: str, source: str, *fields: dict) -> dict:
    return struct(source, field('type', kind, True, source='A:30-63 (an exact string)'), ID, ACTOR, *fields)


TYPES = {
    # the activities Mastodon dispatches (A:30-63); any other type gets no class and is ignored (A:24-26)
    'Create': activity('CreateType', 'act/create.rb:13-30',
                       field('object', 'Status', True, source='act/create.rb:15 (an embedded Note or converted type; '
                                                              'a string is dereferenced, A:133-139)')),
    'Update': activity('UpdateType', 'act/update.rb:7-42',
                       field('object', 'UpdatedObject', True, source='act/update.rb:12-16')),
    'UpdatedObject': union('act/update.rb:12-16 (an account, or a status; any other type: nothing)',
                           'Status', 'Actor'),
    'Delete': activity('DeleteType', 'act/delete.rb:4-56',
                       field('object', 'ObjectRef', True, source='act/delete.rb:21, 47-48')),
    'Follow': activity('FollowType', 'act/follow.rb:6-38',
                       field('object', 'ObjectRef', True, source='act/follow.rb:7-9')),
    'Accept': activity('AcceptType', 'act/accept.rb:4-26',
                       field('object', 'AnsweredFollow', True, source='act/accept.rb:6, 9-11 (nil: NoMethodError)')),
    'Reject': activity('RejectType', 'act/reject.rb:4-29',
                       field('object', 'AnsweredFollow', True, source='act/reject.rb:6-12')),
    # Mastodon's own Follow id (A:156-157), or an embedded Follow whose actor is the local follower (act/accept.rb:
    # 19-26, 72-74)
    'AnsweredFollow': union('act/accept.rb:6-11, 19-26', 'String', 'EmbeddedFollow'),
    'EmbeddedFollow': struct('act/accept.rb:9-11, 72-74', field('type', 'FollowType', True),
                             field('actor', 'ObjectRef', True, source='act/accept.rb:20-22, 72-74')),
    'Undo': activity('UndoType', 'act/undo.rb:4-19',
                     field('object', 'Undone', True, source='act/undo.rb:5 (nil: NoMethodError)')),
    # routed by the embedded type (act/undo.rb:5-18): a bare id finds a boost, a follow or a block, never a like
    'Undone': union('act/undo.rb:5-18', 'String', 'UndoneFollow', 'UndoneLike', 'UndoneAnnounce', 'UndoneBlock',
                    'UndoneAccept'),
    'UndoneFollow': struct('act/undo.rb:89-101', field('type', 'FollowType', True),
                           field('object', 'ObjectRef', True, source='act/undo.rb:89-90')),
    'UndoneLike': struct('act/undo.rb:103-114', field('type', 'LikeType', True),
                         field('object', 'ObjectRef', True, source='act/undo.rb:103-105')),
    'UndoneAnnounce': struct('act/undo.rb:72-83', field('type', 'AnnounceType', True),
                             field('id', 'String', True, source='act/undo.rb:72-74 (the boost by its uri)')),
    'UndoneBlock': struct('act/undo.rb:116-126', field('type', 'BlockType', True),
                          field('object', 'ObjectRef', True, source='act/undo.rb:116-118')),
    'UndoneAccept': struct('act/undo.rb:85-87', field('type', 'AcceptType', True),
                           field('object', 'ObjectRef', True, source='act/undo.rb:85-87')),
    'Like': activity('LikeType', 'act/like.rb:4-14', field('object', 'ObjectRef', True, source='act/like.rb:5-7')),
    'Announce': activity('AnnounceType', 'act/announce.rb:4-30',
                         field('object', 'Value', True, source='act/announce.rb:6; A:100-117'),
                         TO, CC, field('published', 'Option<String>', False, source='act/announce.rb:22')),
    'Block': activity('BlockType', 'act/block.rb:4-21', field('object', 'ObjectRef', True, source='act/block.rb:5-7')),
    'Flag': activity('FlagType', 'act/flag.rb:6-26',
                     field('object', 'Vec<ObjectRef>', True, 'one_or_many', 'act/flag.rb:34-36'),
                     field('content', 'Option<String>', False, source='act/flag.rb:42-44 (the report comment)')),
    'Add': activity('AddType', 'act/add.rb:4-31',
                    field('target', 'ObjectRef', True, source='act/add.rb:5-8 (the actor\'s featured collection)'),
                    field('object', 'Value', True, source='act/add.rb:20-25')),
    'Remove': activity('RemoveType', 'act/remove.rb:4-35',
                       field('target', 'ObjectRef', True, source='act/remove.rb:5-8'),
                       field('object', 'Value', True, source='act/remove.rb:20-26')),

    # a status: a Note or Question, or a type Mastodon converts (A:9-10). A converted object's text is its name, its
    # summary and a link to it: its `content` is not shown (SP:48-56)
    'Status': struct(
        'act/create.rb:13-120; SP',
        field('type', 'StatusType', True, source='act/create.rb:15; A:80-90'),
        field('id', 'Url', True, source='act/create.rb:15; JLD:83-90 (http(s), of the signer\'s host)'),
        field('content', 'Option<String>', False, source='SP:40-46'),
        field('contentMap', 'Option<Map<String,String>>', False, source='SP:43-44, 198-201'),
        field('name', 'Option<String>', False, source='SP:72-78'),
        field('summary', 'Option<String>', False, source='SP:58-70'),
        field('sensitive', 'Option<Value>', False, source='SP:97-99 (truthy)'),
        field('published', 'Option<String>', False, source='SP:80-85'),
        field('updated', 'Option<String>', False, source='SP:87-91; process_status_update_service.rb:25-31'),
        field('url', 'Option<Value>', False, source='SP:33-38; JLD:30-46'),
        TO, CC,
        field('inReplyTo', 'Option<ObjectRef>', False, source='act/create.rb:391-405'),
        field('tag', 'Option<Vec<Tag>>', False, 'one_or_many', 'act/create.rb:203-215'),
        field('attachment', 'Option<Vec<Attachment>>', False, 'one_or_many', 'act/create.rb:269-308')),
    # a tag of another type is passed over (act/create.rb:203-215): a Hashtag needs a name, a Mention an href
    'Tag': union('act/create.rb:203-247', 'Hashtag', 'Mention', 'Emoji', 'OtherTag'),
    'Hashtag': struct('act/create.rb:226-234', field('type', 'HashtagType', True), field('name', 'String', True)),
    'Mention': struct('act/create.rb:236-247', field('type', 'MentionType', True), field('href', 'Url', True)),
    'Emoji': struct('app/lib/activitypub/parser/custom_emoji_parser.rb:14-20', field('type', 'EmojiType', True),
                    field('name', 'String', True), field('icon', 'Value', True)),
    'OtherTag': struct('act/create.rb:203-215 (read, not used)', field('type', 'OtherTagType', True)),
    # an attachment with no usable url is passed over, the status kept (act/create.rb:277;
    # app/lib/activitypub/parser/media_attachment_parser.rb:17-22)
    'Attachment': struct('act/create.rb:269-308; media_attachment_parser.rb',
                         field('url', 'Option<AttachmentUrl>', False, 'skip_error',
                               'media_attachment_parser.rb:17-22 (none: passed over, tests/mastodon_inbox.py)'),
                         field('mediaType', 'Option<String>', False, source='media_attachment_parser.rb:45-47'),
                         field('name', 'Option<String>', False, source='media_attachment_parser.rb:31-35'),
                         field('summary', 'Option<String>', False, source='media_attachment_parser.rb:31-35')),
    'AttachmentUrl': union('media_attachment_parser.rb:17-22 (a string, a Link, or a list: the first)',
                           'Url', 'Link', 'Vec<Value>'),
    'Link': struct('JLD:30-46', field('href', 'Url', True)),
    'ObjectRef': union('JLD:67-69 (value_or_id)', 'String', 'IdentifiedObject'),
    'IdentifiedObject': struct('JLD:67-69', field('id', 'String', True)),

    # an actor, as Mastodon fetches and stores it (app/services/activitypub/fetch_remote_actor_service.rb:26-38; PAS)
    'Actor': struct(
        'fetch_remote_actor_service.rb:26-38; PAS:15-180',
        field('type', 'ActorType', True, source='fetch_remote_actor_service.rb:9, 28, 75-77'),
        field('id', 'Url', True, source='JLD:235-236 (the URL fetched); PAS:18'),
        field('preferredUsername', 'String', True, source='fetch_remote_actor_service.rb:30; app/models/account.rb:78'),
        field('inbox', 'Endpoint', True, source='PAS:18, 109, 120-130 (blank: no account)'),
        field('outbox', 'Option<Endpoint>', False, source='PAS:110'),
        field('followers', 'Option<Endpoint>', False, source='PAS:112'),
        field('following', 'Option<Endpoint>', False, source='PAS:113'),
        field('endpoints', 'Option<Endpoints>', False, source='PAS:111'),
        field('publicKey', 'PublicKeyRef', True, source='PAS:146, 238-246 (missing: no inbox signature of the '
                                                         'actor verifies)'),
        field('name', 'Option<String>', False, source='PAS:134'),
        field('summary', 'Option<String>', False, source='PAS:135'),
        field('url', 'Option<Value>', False, source='PAS:114, 248-258, 269-274'),
        field('icon', 'Option<ImageRef>', False, 'skip_error', 'PAS:151-161, 223-236'),
        field('image', 'Option<ImageRef>', False, 'skip_error', 'PAS:151-161, 223-236'),
        field('attachment', 'Option<Vec<Value>>', False, 'skip_error', 'PAS:260-267 (an array, or nothing is read)'),
        field('manuallyApprovesFollowers', 'Option<Value>', False, source='PAS:136'),
        field('discoverable', 'Option<Value>', False, source='PAS:139'),
        field('indexable', 'Option<Value>', False, source='PAS:140'),
        field('published', 'Option<String>', False, source='PAS:117'),
        field('featured', 'Option<Value>', False, source='PAS:68, 133, 197-199')),
    'Endpoint': union('PAS:120-130 (a string, a list: the first, or an object\'s id)', 'Url', 'Vec<Value>',
                      'IdentifiedObject'),
    'Endpoints': struct('PAS:111', field('sharedInbox', 'Option<Endpoint>', False)),
    'PublicKeyRef': union('PAS:238-246 (an object, a list: the first, or a URL fetched)',
                          'PublicKey', 'Vec<PublicKey>', 'Url'),
    'PublicKey': struct('PAS:238-246', field('publicKeyPem', 'String', True)),
    # an image object, or a list of them (the first): a bare URL is fetched as a document, not as an image
    'ImageRef': union('PAS:223-236', 'Image', 'Vec<Image>'),
    'Image': struct('PAS:223-236', field('type', 'ImageType', True), field('url', 'AttachmentUrl', True)),
    'Webfinger': struct('app/lib/webfinger.rb:44-47',
                        field('subject', 'String', True, source='app/lib/webfinger.rb:45'),
                        field('links', 'Vec<WebfingerLink>', True, source='app/lib/webfinger.rb:34-42')),
    'WebfingerLink': struct('app/lib/webfinger.rb:34-42', field('rel', 'Option<String>', False),
                            field('type', 'Option<String>', False), field('href', 'Option<String>', False)),
    # followers, following and outbox: totalItems a number, or it is not counted (PAS:296-308)
    'Collection': struct('PAS:288-308', field('totalItems', 'Option<i64>', False, 'skip_error', 'PAS:303'),
                         field('first', 'Option<Value>', False, source='PAS:304')),
}
for name, accepted in {'CreateType': ['Create'], 'UpdateType': ['Update'], 'DeleteType': ['Delete'],
                       'FollowType': ['Follow'], 'AcceptType': ['Accept'], 'RejectType': ['Reject'],
                       'UndoType': ['Undo'], 'LikeType': ['Like'], 'AnnounceType': ['Announce'],
                       'BlockType': ['Block'], 'FlagType': ['Flag'], 'AddType': ['Add'], 'RemoveType': ['Remove'],
                       'StatusType': ['Note', 'Question', 'Image', 'Audio', 'Video', 'Article', 'Page', 'Event'],
                       'ActorType': ['Application', 'Group', 'Organization', 'Person', 'Service'],
                       'HashtagType': ['Hashtag'], 'MentionType': ['Mention'], 'EmojiType': ['Emoji'],
                       'ImageType': ['Image']}.items():
    TYPES[name] = values('A:9-10, 30-63; fetch_remote_actor_service.rb:9', *accepted)
TYPES['OtherTagType'] = newtype('act/create.rb:203-215', 'String')


def contract() -> dict:
    return {'server': 'mastodon', 'sources': ['mastodon 4.5.19 (ad0c9ce), read by hand: interop/mastodon_rules.py'],
            'objects': {}, 'types': TYPES}


if __name__ == '__main__':  # pragma: no cover - a command line
    json.dump(contract(), sys.stdout, indent=1)
    sys.stdout.write('\n')
