"""The modern UI's design tokens (modern UI spec §5, plan P0 task 6).

- `app.tokens.schema`: the format, and its JSON Schema.
- `app.tokens.validate`: parsing untrusted JSON into checked values, with WCAG contrast.
- `app.tokens.compile`: checked values as a CSS layer.
- Here: storing a set, and which sets a page links, in the precedence of §5.3:
  1. the defaults (`tokens.default.css`, part of modern.css);
  2. the domain's set;
  3. the context's: the community or profile the page is about. Logged-out visitors see it (MU28); a signed-in viewer
     sees it unless they turned community themes off, or this community's;
  4. the viewer's own set.
  The viewer's settings (the `viewer` layer) come after all of them.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache

from flask import has_request_context, request, url_for
from flask_login import current_user

from app import db
import app.models as models
import app.storefront as storefront
from app.clock import utcnow
from app.tokens.access import owner_visible
from app.tokens.compile import compile_css
from app.tokens.validate import MAX_BYTES, ParsedTokens, parse

# A profile's set is what visitors to that profile see (MU7); a user's is that user's own theme, over every page they
# view (§5.3 layer 4). Both are owned by the user's id.
KINDS = ('domain', 'community', 'profile', 'user')
_MEMO = 'pyfedi.token_sets'   # in the request's environ, one lookup per owner per request
CONTEXT_KINDS = ('community', 'profile')
DEFAULT_PATH = os.path.join(os.path.dirname(__file__), 'default.tokens.json')
DEFAULT_CSS_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'css', 'modern',
                                'tokens.default.css')


@lru_cache(maxsize=1)
def default_tokens() -> ParsedTokens:
    with open(DEFAULT_PATH, encoding='utf-8') as handle:
        tokens, failures = parse(json.load(handle))
    if failures:   # the shipped defaults are checked by the suite; a broken file must never serve
        raise ValueError('default token set: ' + '; '.join(failures))
    return tokens


def default_css() -> str:
    return compile_css(default_tokens(), 'default')


def load(raw: str | bytes) -> tuple[dict | None, list[str]]:
    """Text a person supplied (a file, a request body), as a JSON object ready to `store`, or the reasons it is not."""
    if len(raw) > MAX_BYTES:
        return None, [f'a token set is at most {MAX_BYTES // 1024} KB']
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None, ['not JSON']
    tokens, failures = parse(data)
    return (data, []) if tokens is not None else (None, failures)


def find(kind: str, owner_id: int):
    """The stored set of owner (`kind`, `owner_id`), or None. Memoised for the request."""
    if kind not in KINDS or not isinstance(owner_id, int) or isinstance(owner_id, bool):
        return None
    memo = request.environ.setdefault(_MEMO, {}) if has_request_context() else {}
    if (kind, owner_id) not in memo:
        memo[(kind, owner_id)] = db.session.query(models.TokenSet).filter_by(owner_kind=kind, owner_id=owner_id).first()
    return memo[(kind, owner_id)]


def store(kind: str, owner_id: int, data) -> list[str]:
    """Validate `data` and make it owner (`kind`, `owner_id`)'s published set; the failures, and nothing stored, when
    it is not valid. The caller commits."""
    if kind not in KINDS:
        return [f'unknown owner kind {kind!r}']
    tokens, failures = parse(data)
    if tokens is None:
        return failures
    row = db.session.query(models.TokenSet).filter_by(owner_kind=kind, owner_id=owner_id).first()
    if row is None:
        db.session.add(models.TokenSet(owner_kind=kind, owner_id=owner_id, published=data, version=1, updated_at=utcnow()))
    else:
        row.published, row.version, row.updated_at = data, row.version + 1, utcnow()
    if has_request_context():
        request.environ.pop(_MEMO, None)
    return []


def stylesheet(row) -> str:
    """Stored set `row` compiled into its layer. A stored set that no longer validates (the rules got stricter since)
    serves as an empty layer, never unchecked."""
    tokens, _failures = parse(row.published)
    if tokens is None:
        return f'/* this token set no longer validates */\n@layer tokens.{_layer(row.owner_kind)} {{}}\n'
    return compile_css(tokens, _layer(row.owner_kind))


def _layer(kind: str) -> str:
    return 'context' if kind in CONTEXT_KINDS else kind   # domain, user


def _href(row) -> str:
    return url_for('tokens.stylesheet', kind=row.owner_kind, owner_id=row.owner_id, v=row.version)


def context_allowed(kind: str, owner_id: int) -> bool:
    """Whether this viewer is shown a community's or profile's set (§5.3 layer 3; MU28 for logged-out visitors)."""
    if not current_user.is_authenticated:
        return True
    if not current_user.allow_community_themes:
        return False
    return kind != 'community' or current_user.community_theme_allowed(owner_id)


def token_stylesheets(context=None) -> list[str]:
    """The URLs of the token stylesheets this page links after the defaults, in precedence order. `context` is the
    page's (kind, owner id): a community's or a profile's, or None. Whether the owner may be seen at all is the
    `app.tokens.access`'s to decide, so a link here never shows what the stylesheet would refuse."""
    rows = [find('domain', storefront.current_storefront().instance_id)]
    if isinstance(context, (tuple, list)) and len(context) == 2 and context[0] in CONTEXT_KINDS:
        kind, owner_id = context
        if isinstance(owner_id, int) and context_allowed(kind, owner_id) and owner_visible(kind, owner_id):
            rows.append(find(kind, owner_id))
    if current_user.is_authenticated:
        rows.append(find('user', current_user.id))
    return [_href(row) for row in rows if row is not None]
