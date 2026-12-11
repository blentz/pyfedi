"""Whether PeerTube 8.3.1 acts on a document we send or serve (spec 2026-12-11-federation-interop-contracts-design.md
§3.7). The shapes are in tests/fixtures/ap_contracts/peertube.json (interop/peertube_rules.py, read by hand from
PeerTube's source); this module routes a delivery as PeerTube's inbox does and adds the rules that relate fields or
need what the receiving PeerTube holds. Paths are under PeerTube's `server/core/` at v8.3.1: V/ is
helpers/custom-validators/activitypub/, P/ lib/activitypub/process/, VC lib/activitypub/video-comments.ts.

`peertube_inbox(activity, PeerTube(...))` answers what stops PeerTube acting on a delivery, [] when nothing does."""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable
from urllib.parse import urlsplit

from tests.ap_peer_contract import check, contract

PUBLIC = ('https://www.w3.org/ns/activitystreams#Public', 'as:Public')   # helpers/activity-pub-utils.ts:62-70
ACCOUNT_TYPES = ('Person', 'Application', 'Service', 'Organization')   # helpers/actors.ts:15-22
ACTOR_TYPES = ACCOUNT_TYPES + ('Group',)
CHECKED = ('Create', 'Update', 'Delete', 'Follow', 'Accept', 'Reject', 'Announce', 'Undo', 'Like', 'View', 'Flag',
           'Dislike', 'ApproveReply', 'RejectReply', 'Download')   # V/activity.ts:43-59
UNDONE = {'Follow': 'UndoneFollow', 'Like': 'UndoneLike', 'Dislike': 'UndoneDislike', 'Announce': 'UndoneAnnounce',
          'Create': 'UndoneCreate'}   # V/activity.ts:157-161
USERNAME = re.compile(r'^[A-Za-z0-9\-_.:]+$')   # V/actor.ts:40-45
IMAGE_TYPES = {'image/png': '.png', 'image/gif': '.gif', 'image/webp': '.webp', 'image/jpg': '.jpg',
               'image/jpeg': '.jpg'}   # initializers/constants.ts:875-884, 934
TLD = re.compile(r'\.[a-z¡-￿]{2,}$', re.IGNORECASE)   # validator.js isFQDN, require_tld
MAX_COMMENTS = 100   # initializers/constants.ts:966 (ACTIVITY_PUB.MAX_RECURSION_COMMENTS)


@dataclass
class PeerTube:
    """The receiving server. `kinds(url)` names what a URL is ('Person', 'Group', 'Video', 'Comment', ...) or None;
    `authors(url)` the account a comment it holds is by; `fetch(url)` what a fetch of url gets (None: nothing)."""
    host: str
    kinds: Callable[[str], str | None] = lambda url: None
    authors: Callable[[str], str | None] | None = None
    fetch: Callable[[str], dict | None] | None = None
    personal: bool = False   # delivered to an account's or channel's own inbox (controllers/activitypub/inbox.ts:30-48)

    def local(self, url) -> bool:
        return host(url) == self.host


def host(url) -> str | None:
    return (urlsplit(url).hostname or '').lower() or None if isinstance(url, str) else None


def url_valid(url) -> bool:
    """V/misc.ts:8-27: http or https, a host with a top-level domain, at most 2000 characters (constants.ts:536)."""
    if not isinstance(url, str) or not 3 <= len(url) <= 2000:
        return False
    parts = urlsplit(url)
    return parts.scheme in ('http', 'https') and bool(parts.hostname) and bool(TLD.search(parts.hostname))


def get_id(value):
    """getAPId (lib/activitypub/activity.ts:6-10): a string, or an object's id."""
    return value if isinstance(value, str) else value.get('id') if isinstance(value, dict) else None


def as_array(value) -> list:
    return [] if value is None else value if isinstance(value, list) else [value]


def _checked(document, kind: str, path: str) -> list[str]:
    refusals, losses = check(document, kind, contract('peertube'), path)
    return refusals + losses


def base(activity: dict, path: str) -> list[str]:
    """V/misc.ts:29-48 (isBaseActivityValid): every URL it checks, as isActivityPubUrlValid reads it."""
    problems = []
    if not url_valid(activity.get('id')):
        problems.append(f'{path}.id: {activity.get("id")!r} is not a URL PeerTube takes (V/misc.ts:31)')
    if not url_valid(get_id(activity.get('actor'))):
        problems.append(f'{path}.actor: not a URL PeerTube takes (V/misc.ts:32, 43-48)')
    for key in ('to', 'cc'):
        if key in activity and not (isinstance(activity[key], (str, list)) and
                                    all(url_valid(item) for item in as_array(activity[key]))):
            problems.append(f'{path}.{key}: {activity[key]!r}: absent, a URL or a list of URLs only (V/misc.ts:37-41)')
    return problems


def _date(value) -> bool:
    try:
        datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return False
    return isinstance(value, str)


def comment(note: dict, path: str) -> list[str]:
    """V/video-comments.ts:7-28 beyond the shapes: the URLs, the date, and a public or unlisted audience."""
    problems = []
    for key in ('id', 'inReplyTo'):
        if note.get(key) is not None and not url_valid(note[key]):
            problems.append(f'{path}.{key}: not a URL PeerTube takes (V/video-comments.ts:21, 23)')
    if note.get('published') is not None and not _date(note['published']):
        problems.append(f'{path}.published: not an ISO 8601 date (V/video-comments.ts:24)')
    if note.get('content') == '':
        problems.append(f'{path}.content: empty (V/video-comments.ts:38-40)')
    if not any(item in PUBLIC for key in ('to', 'cc') for item in as_array(note.get(key))):
        problems.append(f'{path}: neither public nor unlisted (V/video-comments.ts:27)')
    return problems


def thread(url: str, server: PeerTube, path: str, depth: int = 0) -> list[str]:
    """VC:63-133, 234-289: PeerTube fetches a comment it does not hold and walks its inReplyTo to a video or to a
    comment it holds; a step that is neither a video nor a public comment, by an account of its own host, fails."""
    kind = server.kinds(url)
    if kind in ('Video', 'Comment'):
        return []
    if depth > MAX_COMMENTS:
        return [f'{path}: a thread deeper than {MAX_COMMENTS} (VC:237-240)']
    document = server.fetch(url) if server.fetch else None
    if isinstance(document, dict) and document.get('type') == 'Video':
        return []
    if not isinstance(document, dict) or document.get('type') != 'Note':
        return [f'{path}: {url} is neither a video nor a comment PeerTube can fetch (VC:63-86, 242)']
    problems = _checked(document, 'FetchedComment', path) + comment(document, path)
    author = document.get('attributedTo')
    if isinstance(author, str) and host(author) != host(url):
        problems.append(f'{path}.attributedTo: {author} is not of the host of {url} (VC:251-254)')
    if host(document.get('id')) != host(url):
        problems.append(f'{path}.id: not of the host it was fetched from (VC:256-259)')
    if isinstance(author, str) and server.kinds(author) not in (None,) + ACCOUNT_TYPES:
        problems.append(f'{path}.attributedTo: {author} is a {server.kinds(author)}, not an account (VC:261-269)')
    if problems:
        return problems
    return thread(document['inReplyTo'], server, f'{path}.inReplyTo', depth + 1)


def peertube_inbox(activity: dict, server: PeerTube, signer: str | None = None, path: str = '$') -> list[str]:
    """What stops PeerTube 8.3.1 acting on `activity` delivered to its inbox, signed by `signer`'s key (the actor's,
    when not given); [] when nothing does."""
    signer = signer or get_id(activity.get('actor'))
    kind = activity.get('type')
    if kind not in CHECKED:
        return [f'{path}: PeerTube has no case for a {kind} (V/activity.ts:61-64)']
    problems = base(activity, path)
    if get_id(activity.get('actor')) != signer:
        problems.append(f'{path}.actor: {get_id(activity.get("actor"))} did not sign it ({signer} did; '
                        f'P/process.ts:79-86)')
    target = activity.get('object')
    if kind == 'Undo':
        undone = target.get('type') if isinstance(target, dict) else None
        if undone not in UNDONE:
            return problems + [f'{path}: PeerTube takes no Undo of {undone or "a reference"} (V/activity.ts:154-163)']
        problems += _checked(activity, 'Undo', path) + base(target, f'{path}.object')
        inner = get_id(target.get('object'))
        if undone in ('Like', 'Dislike') and not (server.local(inner) and server.kinds(inner) == 'Video'):
            problems.append(f'{path}.object.object: {inner} is no video here (P/process-undo.ts:74-75, 98-99)')
        if undone == 'Create':
            problems.append(f'{path}: PeerTube undoes only a cache file\'s Create (P/process-undo.ts:36-44)')
        return problems
    problems += _checked(activity, kind, path)
    reference = get_id(target) if not isinstance(target, list) else None
    signed_by = server.kinds(signer)
    if kind in ('Like', 'Dislike', 'Flag', 'Follow') or (kind == 'Create' and isinstance(target, dict) and
                                                          target.get('type') == 'Note'):
        if signed_by not in (None,) + ACCOUNT_TYPES:
            problems.append(f'{path}.actor: {signer} is a {signed_by}: PeerTube takes a {kind} only from an account '
                            f'(P/process-like.ts:31-32, process-flag.ts:31-32, process-create.ts:148-149, '
                            f'process-follow.ts:115)')
    if kind == 'Create' and isinstance(target, dict) and target.get('type') == 'Note':
        problems += comment(target, f'{path}.object')
        if not problems:
            problems += thread(target['id'], server, f'{path}.object')
    elif kind == 'Update' and isinstance(target, dict) and target.get('type') in ACTOR_TYPES:
        if target.get('id') != signer:
            problems.append(f'{path}.object.id: an actor updates only itself (P/process-update.ts:43-49)')
        problems += _actor(target, f'{path}.object', server)
    elif kind == 'Delete':
        problems += _deleted(activity, reference, signer, server, f'{path}.object')
    elif kind == 'Follow' and not (server.local(reference) and server.kinds(reference) in ACTOR_TYPES):
        problems.append(f'{path}.object: {reference} is no account or channel here (P/process-follow.ts:40-43)')
    elif kind in ('Accept', 'Reject') and not server.personal:
        problems.append(f'{path}: PeerTube takes an {kind} only at the follower\'s own inbox, not the shared one '
                        f'(P/process-{kind.lower()}.ts:7-9)')
    elif kind in ('Like', 'Dislike') and not (server.local(reference) and server.kinds(reference) == 'Video'):
        problems.append(f'{path}.object: {reference} is no video here: a {kind} of anything else is ignored '
                        f'(P/process-{kind.lower()}.ts:30-35)')
    elif kind == 'Announce':
        if signed_by not in (None, 'Application', 'Group'):
            problems.append(f'{path}.actor: PeerTube takes no Announce from a {signed_by} (P/process-announce.ts:21-22)')
        if host(activity.get('id')) != host(signer):
            problems.append(f'{path}.id: not of the announcer\'s host (P/process-announce.ts:38-42)')
        if server.kinds(reference) != 'Video':
            problems.append(f'{path}.object: {reference} is no video: PeerTube shares only videos '
                            f'(P/process-announce.ts:36, 44-45)')
    elif kind == 'Flag':
        content = activity.get('content')
        if isinstance(content, str) and not 2 <= len(content) <= 3000:
            problems.append(f'{path}.content: {len(content)} characters, not 2 to 3000 (helpers/custom-validators/'
                            f'abuses.ts:10-12)')
        named = get_id(as_array(target)[0]) if as_array(target) else None
        if named and not url_valid(named):
            problems.append(f'{path}.object: not a URL PeerTube takes (V/activity.ts:72)')
        if named and server.kinds(named) not in ('Video', 'Comment') + ACCOUNT_TYPES:
            problems.append(f'{path}.object: {named} is no video, comment or account here (P/process-flag.ts:52-62)')
    return problems


def _deleted(activity: dict, reference, signer: str, server: PeerTube, path: str) -> list[str]:
    """P/process-delete.ts:219-354: an actor deletes itself (`actor` the string itself); a comment goes at its
    author's word or its video's owner's; a video at its owner's."""
    if activity.get('actor') == reference:
        return []
    kind = server.kinds(reference)
    if kind is None:
        return [f'{path}: {reference}: PeerTube holds no such comment or video (P/process-delete.ts:242-246, 267)']
    if server.authors and server.authors(reference) != signer:
        return [f'{path}: {reference} is not {signer}\'s (P/process-delete.ts:333-335)']
    return []


def _actor(document: dict, path: str, server: PeerTube | None, url: str | None = None) -> list[str]:
    """V/actor.ts:68-86, and what creating the actor needs (lib/activitypub/actors/)."""
    problems = []
    for key in ('id', 'inbox'):
        if not url_valid(document.get(key)):
            problems.append(f'{path}.{key}: not a URL PeerTube takes (V/actor.ts:74-75)')
    for key in ('outbox', 'following', 'followers'):
        if document.get(key) and not url_valid(document[key]):
            problems.append(f'{path}.{key}: not a URL PeerTube takes (V/actor.ts:80-82)')
    shared = (document.get('endpoints') or {}).get('sharedInbox') if isinstance(document.get('endpoints'), dict) else None
    if shared and not url_valid(shared):
        problems.append(f'{path}.endpoints.sharedInbox: not a URL PeerTube takes (V/actor.ts:10-17)')
    name = document.get('preferredUsername')
    if isinstance(name, str) and not USERNAME.match(name):
        problems.append(f'{path}.preferredUsername: not a PeerTube actor name (V/actor.ts:40-45)')
    key = document.get('publicKey') if isinstance(document.get('publicKey'), dict) else {}
    pem = key.get('publicKeyPem')
    if isinstance(pem, str) and not (pem.startswith('-----BEGIN PUBLIC KEY-----') and
                                     '-----END PUBLIC KEY-----' in pem and 10 <= len(pem) <= 5000):
        problems.append(f'{path}.publicKey.publicKeyPem: not a PEM public key PeerTube takes (V/actor.ts:32-38)')
    if key and key.get('owner') != document.get('id'):
        problems.append(f'{path}.publicKey.owner: not the actor\'s id (V/actor.ts:78)')
    if url is not None and host(document.get('id')) != host(url):
        problems.append(f'{path}.id: not of the host it was fetched from (actors/shared/url-to-object.ts:31-34)')
    if document.get('type') == 'Group':
        problems += _channel(document, path, server)
    for which in ('icon', 'image'):
        for index, image in enumerate(as_array(document.get(which))):
            if not _image(image):
                problems.append(f'{path}.{which}[{index}]: an image PeerTube cannot take: dropped '
                                f'(actors/shared/object-to-model-attributes.ts:41-53)')
    return problems


def _image(image) -> bool:
    """object-to-model-attributes.ts:41-53: an Image with a URL string, of a type, or an extension, PeerTube keeps."""
    if not isinstance(image, dict) or image.get('type') != 'Image' or not url_valid(image.get('url')):
        return False
    if image.get('mediaType'):
        return image['mediaType'] in IMAGE_TYPES
    return '.' + urlsplit(image['url']).path.rsplit('.', 1)[-1].lower() in set(IMAGE_TYPES.values())


def _channel(group: dict, path: str, server: PeerTube | None) -> list[str]:
    """V/actor.ts:83-85, V/misc.ts:56-63, actors/get.ts:59-61, 87-91, 117-131: a Group is a channel, and a channel
    is an account's: of its attributedTo, one must be a Person of the Group's own host."""
    named = [entry for entry in as_array(group.get('attributedTo'))
             if url_valid(entry) or (isinstance(entry, dict) and entry.get('type') in ('Group', 'Person') and
                                     url_valid(entry.get('id')))]
    if not named:
        return [f'{path}.attributedTo: names no account: PeerTube refuses the Group (V/actor.ts:83-85)']
    problems = []
    name = group.get('name')
    if isinstance(name, str) and not 1 <= len(name) <= 120:
        problems.append(f'{path}.name: {len(name)} characters: a channel\'s is 1 to 120 '
                        f'(models/video/video-channel.ts:171)')
    if server is None or server.fetch is None:
        return problems
    for entry in named:
        owner = server.fetch(get_id(entry))
        if isinstance(owner, dict) and owner.get('type') == 'Person' and host(owner.get('id')) == host(group.get('id')):
            return problems
    return problems + [f'{path}.attributedTo: no Person of the Group\'s host among {[get_id(e) for e in named]}: '
                       f'"Cannot find account attributed to video channel" (actors/get.ts:87-91, 117-131)']


def peertube_reads(document: dict, kind: str, server: PeerTube | None = None, url: str | None = None) -> list[str]:
    """What stops PeerTube creating an actor (`Actor`), or reading a WebFinger answer or a collection, fetched at url."""
    problems = _checked(document, kind, '$')
    if kind == 'Actor':
        problems += _actor(document, '$', server, url)
    if kind == 'Webfinger':
        self_link = next((link for link in document.get('links') or [] if isinstance(link, dict) and
                          link.get('rel') == 'self'), None)
        if self_link is None or not url_valid(self_link.get('href')):
            problems.append('$.links: no self link to a URL PeerTube takes (lib/activitypub/actors/webfinger.ts:48-51)')
    return problems
