"""Lemmy 1.0's REST API, /api/v4 (spec docs/superpowers/specs/2026-11-30-lemmy-v4-design.md): a second adapter over
the handlers /api/v3 uses, alpha's and the shared ones, with Lemmy 1.0's paths, types, cursors and errors. Its own
blueprint, as its errors have another shape and Flask registers error handlers per blueprint."""
from flask import Blueprint

bp = Blueprint('lemmy_v4', __name__, url_prefix='/api/v4')
