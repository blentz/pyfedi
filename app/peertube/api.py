"""PeerTube's blueprint with every route module registered on it, for app/__init__ to register (as app.mastodon.api)."""
from app.peertube import bp
# each registers its routes on bp
from app.peertube import abuses, actions, actors, auth, channels, creator, history, links, me, notifications, signup, \
    subscriptions, upload, videos  # noqa: F401

__all__ = ['bp']
