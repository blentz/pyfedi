"""Lemmy 1.0's blueprint with every route module registered on it, registered by app/__init__ through app.lemmy.api."""
from app.lemmy.v4 import bp
# each registers its routes on bp
from app.lemmy.v4 import account, admin, comments, communities, errors, images, inbox, moderation, multi, persons, \
    posts, site  # noqa: F401

__all__ = ['bp']
