"""Lemmy 1.0's blueprint with every route module registered on it, registered by app/__init__ through app.lemmy.api."""
from app.lemmy.v4 import bp
# each registers its routes on bp
from app.lemmy.v4 import account, errors, inbox, moderation, multi, site  # noqa: F401

__all__ = ['bp']
