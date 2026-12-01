"""The token stylesheets and the schema (modern UI spec §5.1, plan P0 task 6).

`GET /tokens/<kind>/<owner_id>.css?v=<version>`: a stored set compiled into its cascade layer. The version in the URL
is the cache key: the current one is cached for good; any other value (or none) redirects to the current one, so an
old link never serves stale colours and a guessed one learns nothing new.

Who may load a set is app.tokens.access's to decide, and every refusal is the same 404, so a probe cannot tell "no
such owner" from "not for you".
"""
from __future__ import annotations

from app import limiter
from flask import Blueprint, Response, abort, jsonify, redirect, request, url_for
from app.tokens import KINDS, classic_names, classic_set, find, stylesheet as compiled
from app.tokens.compile import compile_css
from app.tokens.access import owner_visible
from app.tokens.schema import SCHEMA_VERSION, json_schema

bp = Blueprint('tokens', __name__)

LONG_CACHE = 'public, max-age=31536000, immutable'
# Every set but a domain's: who may see a community's or profile's depends on the reader (a private community's
# members, a local-only owner hidden from visitors), so no shared cache may keep one answer for everyone
PRIVATE_CACHE = 'private, max-age=31536000, immutable'


@bp.route('/tokens/<kind>/<int:owner_id>.css', methods=['GET'])
def stylesheet(kind, owner_id):
    if kind not in KINDS or not owner_visible(kind, owner_id):
        abort(404)
    row = find(kind, owner_id)
    if row is None or row.published is None:   # a draft is never served here (P6's preview is its only reader)
        abort(404)
    if request.args.get('v') != str(row.version):
        return redirect(url_for('tokens.stylesheet', kind=kind, owner_id=owner_id, v=row.version))
    response = Response(compiled(row), mimetype='text/css')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    if kind == 'domain':   # the same for everyone on its own domain, and refused on every other
        response.headers['Cache-Control'] = LONG_CACHE
    else:
        response.headers['Cache-Control'] = PRIVATE_CACHE
        response.vary.add('Cookie')
    return response


@bp.route('/tokens/classic/<name>.css', methods=['GET'])
def classic(name):
    """A shipped classic theme's counterpart (spec §7.2): shipped content, the same for everyone, so cached for good
    under its digest. Which pages link it is token_stylesheets' to decide."""
    tokens, version = classic_set(name) if name in classic_names() else (None, '')
    if tokens is None:
        abort(404)
    if request.args.get('v') != version:
        return redirect(url_for('tokens.classic', name=name, v=version))
    response = Response(compile_css(tokens, 'context'), mimetype='text/css')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = LONG_CACHE
    return response


@bp.route('/tokens/assets/<int:asset_id>.<extension>', methods=['GET'])
def asset(asset_id, extension):
    """An uploaded font or image of a token set's owner (P8), with its checked type and the owner's visibility: the
    same 404 for one this reader may not see as for none. Cached as the owner's stylesheet is."""
    from app import db
    from app.models import TokenAsset
    from app.tokens.assets import EXTENSIONS, read
    row = db.session.get(TokenAsset, asset_id) if 0 < asset_id < 2 ** 31 else None
    if row is None or EXTENSIONS.get(row.kind) != extension or not owner_visible(row.owner_kind, row.owner_id):
        abort(404)
    if request.args.get('v') != row.digest[:12]:
        return redirect(url_for('tokens.asset', asset_id=row.id, extension=extension, v=row.digest[:12]))
    response = Response(read(row), mimetype=row.mime_type)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Content-Security-Policy'] = "default-src 'none'"
    if row.owner_kind == 'domain':
        response.headers['Cache-Control'] = LONG_CACHE
    else:
        response.headers['Cache-Control'] = PRIVATE_CACHE
        response.vary.add('Cookie')
    return response


@bp.route('/tokens/preview/<signed>', methods=['GET'])
@limiter.limit('120 per 5 minutes')   # a full page render each, never cached
def preview(signed):
    """The customizer's preview of a draft (P6; app.tokens.preview)."""
    from app.tokens.preview import render
    return render(signed)


@bp.route('/tokens/preview/<signed>/draft.css', methods=['GET'])
def preview_css(signed):
    from app.tokens.preview import draft_css
    response = Response(draft_css(signed), mimetype='text/css')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.route('/tokens/preview/<signed>/domain.css', methods=['GET'])
def preview_domain_css(signed):
    from app.tokens.preview import domain_css
    response = Response(domain_css(signed), mimetype='text/css')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.route('/tokens/preview/<signed>/compile', methods=['POST'])
@limiter.limit('300 per 5 minutes')   # each live patch a parse and compile
def preview_compile(signed):
    """A live patch from the bridge, compiled (P6). The signature is the authority: no cookie is read here."""
    from app.tokens.preview import compiled
    answer = compiled(signed)
    if isinstance(answer, str):
        answer = Response(answer, mimetype='text/css')
        answer.headers['X-Content-Type-Options'] = 'nosniff'
        answer.headers['Cache-Control'] = 'no-store'
    return answer


@bp.route(f'/tokens/schema/v{SCHEMA_VERSION}.json', methods=['GET'])
def schema():
    response = jsonify(json_schema())
    response.headers['Cache-Control'] = 'public, max-age=86400'
    return response

import app.tokens.api  # noqa: E402,F401  (the token set API, on this blueprint: modern UI P6)
