"""The token stylesheets and the schema (modern UI spec §5.1, plan P0 task 6).

`GET /tokens/<kind>/<owner_id>.css?v=<version>`: a stored set compiled into its cascade layer. The version in the URL
is the cache key: the current one is cached for good; any other value (or none) redirects to the current one, so an
old link never serves stale colours and a guessed one learns nothing new.

Who may load a set is app.tokens.access's to decide, and every refusal is the same 404, so a probe cannot tell "no
such owner" from "not for you".
"""
from __future__ import annotations

from flask import Blueprint, Response, abort, jsonify, redirect, request, url_for
from app import db
import app.models as models
from app.tokens import KINDS, find, stylesheet as compiled
from app.tokens.access import owner_visible
from app.tokens.schema import SCHEMA_VERSION, json_schema

bp = Blueprint('tokens', __name__)

LONG_CACHE = 'public, max-age=31536000, immutable'
PRIVATE_CACHE = 'private, max-age=31536000, immutable'   # a private community's: never in a shared cache


@bp.route('/tokens/<kind>/<int:owner_id>.css', methods=['GET'])
def stylesheet(kind, owner_id):
    if kind not in KINDS or not owner_visible(kind, owner_id):
        abort(404)
    row = find(kind, owner_id)
    if row is None:
        abort(404)
    if request.args.get('v') != str(row.version):
        return redirect(url_for('tokens.stylesheet', kind=kind, owner_id=owner_id, v=row.version))
    response = Response(compiled(row), mimetype='text/css')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    private = kind == 'community' and _private_community(owner_id)
    response.headers['Cache-Control'] = PRIVATE_CACHE if private else LONG_CACHE
    return response


def _private_community(owner_id: int) -> bool:
    return bool(db.session.get(models.Community, owner_id).private)


@bp.route(f'/tokens/schema/v{SCHEMA_VERSION}.json', methods=['GET'])
def schema():
    response = jsonify(json_schema())
    response.headers['Cache-Control'] = 'public, max-age=86400'
    return response
