"""Lemmy's blueprint with every route module registered on it, for app/__init__ to register (as app.peertube.api)."""
from app.lemmy import bp
# each registers its routes on bp
from app.lemmy import account, actions, admin, comments, communities, errors, inbox, moderation, pictrs, posts, reads, \
    settings, site  # noqa: F401

from app.lemmy.v4.api import bp as v4_bp   # Lemmy 1.0's /api/v4, registered with v3's

__all__ = ['bp', 'v4_bp']
