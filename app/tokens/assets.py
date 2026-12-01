"""Fonts and images a token set's owner uploads (modern UI spec §5.1, §5.2, §5.4; plan P8).

- **Fonts:** WOFF2 only, parsed by fontTools and saved again as WOFF2, so what is served is fontTools' own output,
  never the uploaded bytes: a font that does not parse is refused, and tables fontTools does not know are kept only
  as it writes them. At most FONT_BYTES.
- **Images:** PNG, JPEG or WebP, opened by Pillow and encoded again as WebP no larger than IMAGE_EDGE on its longer
  side, which leaves every metadata block (EXIF, XMP, ICC) behind. At most IMAGE_BYTES.
- **Per owner:** at most ASSETS_MAX assets and OWNER_BYTES together.
- Stored under a random name with a `.bin` suffix in MEDIA (served as nothing useful by the static route), and served
  only by `/tokens/assets/<id>.<ext>`, with its checked type and its owner's visibility rules.
- An asset a published set uses cannot be removed; removing an owner removes its assets.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import secrets

from flask import current_app, url_for
from PIL import Image

from app import db
import app.models as models

MEDIA = 'app/static/media/tokens'
_STORED = re.compile(r'/static/media/tokens/[0-9a-f]{32}\.bin')
FONT_BYTES = 512 * 1024
IMAGE_BYTES = 2 * 1024 * 1024
OWNER_BYTES = 4 * 1024 * 1024
ASSETS_MAX = 8
IMAGE_EDGE = 2400
NAME_MAX = 100
EXTENSIONS = {'font': 'woff2', 'image': 'webp'}
MIME = {'font': 'font/woff2', 'image': 'image/webp'}
_NAME_UNSAFE = re.compile(r'[^A-Za-z0-9 ._-]+')


class AssetError(ValueError):
    """An upload an owner cannot add: the message says why."""


def clean_name(name: str) -> str:
    stem = (name or '').replace('\\', '/').rsplit('/', 1)[-1].rsplit('.', 1)[0]
    return (_NAME_UNSAFE.sub('-', stem).strip(' .-') or 'upload')[:NAME_MAX]


SFNT_MAX = 4 * 1024 * 1024   # a font's declared size once decompressed
FONT_LIMITS = {'memory': 512 * 1024 * 1024, 'seconds': 5, 'timeout': 15}
# Run in a child process with -I, its memory and CPU limited (security review: fontTools decompresses a WOFF2 whole,
# so a small file could ask for a great deal of memory). Exit 0 with the font on stdout, 3 for one with no names or
# characters, anything else for one that could not be read.
_FONT_CHILD = """
import io, sys
from fontTools.ttLib import TTFont
font = TTFont(io.BytesIO(sys.stdin.buffer.read()), recalcTimestamp=False)
if 'name' not in font or 'cmap' not in font:
    sys.exit(3)
font.flavor = 'woff2'
out = io.BytesIO()
font.save(out)
sys.stdout.buffer.write(out.getvalue())
"""


def _limits() -> None:   # in the child, before it runs
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (FONT_LIMITS['memory'], FONT_LIMITS['memory']))
    resource.setrlimit(resource.RLIMIT_CPU, (FONT_LIMITS['seconds'], FONT_LIMITS['seconds']))


def font_bytes(data: bytes) -> bytes:
    """`data`, a WOFF2 font, parsed and written again as WOFF2 by fontTools in a limited child process; AssetError
    when it is not one, declares more than SFNT_MAX once decompressed, or will not parse within the limits."""
    import subprocess
    import sys
    if not data.startswith(b'wOF2') or len(data) < 48:
        raise AssetError('A font must be a WOFF2 file.')
    if data[4:8] == b'ttcf':
        raise AssetError('A font collection cannot be used: upload one font.')
    declared = int.from_bytes(data[16:20], 'big')   # totalSfntSize, the WOFF2 header's
    if declared > SFNT_MAX:
        raise AssetError('That font is too large once unpacked.')
    try:
        child = subprocess.run([sys.executable, '-I', '-c', _FONT_CHILD], input=data, capture_output=True,
                               timeout=FONT_LIMITS['timeout'], preexec_fn=_limits, check=False)
    except subprocess.TimeoutExpired as slow:
        raise AssetError('That font could not be read.') from slow
    if child.returncode == 3:
        raise AssetError('That font has no names or no characters.')
    if child.returncode != 0 or not child.stdout.startswith(b'wOF2') or len(child.stdout) > SFNT_MAX:
        raise AssetError('That font could not be read.')
    return child.stdout


def image_bytes(data: bytes) -> tuple[bytes, int, int]:
    """`data`, a PNG, JPEG or WebP image, encoded again as WebP at most IMAGE_EDGE on its longer side, and its size."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in ('PNG', 'JPEG', 'WEBP'):
                raise AssetError('An image must be a PNG, JPEG or WebP file.')
            probe.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            image = image.convert('RGBA' if image.mode in ('RGBA', 'LA', 'P') else 'RGB')
            image.thumbnail((IMAGE_EDGE, IMAGE_EDGE))
            out = io.BytesIO()
            image.save(out, format='WEBP', quality=85)
            return out.getvalue(), image.width, image.height
    except AssetError:
        raise
    except Exception as broken:   # Pillow raises many kinds for what is not an image, or a hostile one
        raise AssetError('That image could not be read.') from broken


def assets_of(kind: str, owner_id: int) -> list:
    return db.session.query(models.TokenAsset).filter_by(owner_kind=kind, owner_id=owner_id) \
        .order_by(models.TokenAsset.id).all()


def asset_kinds(kind: str, owner_id: int) -> dict[int, str]:
    """The owner's assets as id to kind ('font', 'image'): what a set of theirs may name."""
    return {asset.id: asset.kind for asset in assets_of(kind, owner_id)}


def asset_url(asset, signed: str | None = None) -> str:
    """Where `asset` is served; under a preview's signature when `signed` (P8: a draft may name an upload the
    published set does not, which only its editors and the preview may load)."""
    if signed is not None:
        return url_for('tokens.preview_asset', signed=signed, asset_id=asset.id, extension=EXTENSIONS[asset.kind],
                       v=asset.digest[:12])
    return url_for('tokens.asset', asset_id=asset.id, extension=EXTENSIONS[asset.kind], v=asset.digest[:12])


def asset_urls(kind: str, owner_id: int, signed: str | None = None) -> dict[int, str]:
    return {asset.id: asset_url(asset, signed) for asset in assets_of(kind, owner_id)}


def _store(data: bytes) -> str:
    os.makedirs(MEDIA, exist_ok=True)
    name = f'{secrets.token_hex(16)}.bin'
    with open(os.path.join(MEDIA, name), 'xb') as handle:
        handle.write(data)
    return f'/static/media/tokens/{name}'


def read(asset) -> bytes:
    with open(f'app{asset.path}', 'rb') as handle:
        return handle.read()


def add(kind: str, owner_id: int, upload_name: str, data: bytes):
    """Check, re-encode and store `data` as one of the owner's assets; its row (the caller commits). AssetError says
    why one is refused."""
    if data.startswith(b'wOF2'):
        if len(data) > FONT_BYTES:
            raise AssetError(f'A font is at most {FONT_BYTES // 1024} KB.')
        asset_kind, stored, width, height = 'font', font_bytes(data), None, None
    else:
        if len(data) > IMAGE_BYTES:
            raise AssetError(f'An image is at most {IMAGE_BYTES // (1024 * 1024)} MB.')
        asset_kind = 'image'
        stored, width, height = image_bytes(data)
    existing = assets_of(kind, owner_id)
    if len(existing) >= ASSETS_MAX:
        raise AssetError(f'A theme holds at most {ASSETS_MAX} uploads.')
    if sum(asset.size for asset in existing) + len(stored) > OWNER_BYTES:
        raise AssetError(f'A theme\'s uploads are at most {OWNER_BYTES // (1024 * 1024)} MB together.')
    row = models.TokenAsset(owner_kind=kind, owner_id=owner_id, kind=asset_kind, name=clean_name(upload_name),
                            path=_store(stored), mime_type=MIME[asset_kind], size=len(stored),
                            digest=hashlib.sha256(stored).hexdigest(), width=width, height=height,
                            created_at=models.utcnow())
    db.session.add(row)
    db.session.flush()
    return row


def used_by_published(asset) -> bool:
    """Whether the owner's published set names `asset` (a font family or the banner)."""
    from app.tokens import find
    row = find(asset.owner_kind, asset.owner_id)
    return row is not None and row.published is not None and asset.id in referenced(row.published)


def referenced(data) -> set[int]:
    """The asset ids a set (any JSON) names: font families `asset:<id>` and the banner's `asset`."""
    found = set()
    if not isinstance(data, dict):
        return found
    for name in ('body', 'heading'):
        node = data.get('type', {}).get(name) if isinstance(data.get('type'), dict) else None
        value = node.get('$value') if isinstance(node, dict) else None
        if isinstance(value, str) and value.startswith('asset:') and value[6:].isascii() and value[6:].isdigit():
            found.add(int(value[6:]))
    banner = data.get('imagery', {}).get('banner') if isinstance(data.get('imagery'), dict) else None
    value = banner.get('$value') if isinstance(banner, dict) else None
    if isinstance(value, dict) and isinstance(value.get('asset'), int) and not isinstance(value.get('asset'), bool):
        found.add(value['asset'])
    return found


def remove(asset) -> None:
    """Remove `asset` and its stored file (the caller commits). AssetError when the published set uses it."""
    if used_by_published(asset):
        raise AssetError('The published theme uses this upload. Publish one that does not first.')
    path = asset.path
    db.session.delete(asset)
    _unlink(path)


def remove_owner(kind: str, owner_id: int) -> None:
    """Every asset of an owner that is being removed, files and all."""
    for asset in assets_of(kind, owner_id):
        path = asset.path
        db.session.delete(asset)
        _unlink(path)


def _unlink(path: str) -> None:
    """Remove a stored file: only a name `_store` gives, directly inside MEDIA, never through a link."""
    media = os.path.realpath(MEDIA)
    stored = f'app{path}'
    if not _STORED.fullmatch(path or '') or os.path.islink(stored) or \
            os.path.realpath(stored) != os.path.join(media, os.path.basename(path)):
        current_app.logger.info('token assets: %s not removed: not a stored asset', path)
    elif os.path.isfile(stored):
        os.unlink(stored)
