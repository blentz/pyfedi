"""Basic usage statistics for the admin home page: how many anonymous visitors and how many signed-in users the
instance saw in the last 24 hours.

Users seen are counted from `user.last_seen`, which every signed-in request stamps (`app.onion.stamp_activity`).

Anonymous visitors are unique client addresses that loaded a page without being signed in and did not sign in from
that address in the same window. Nothing else records them, so `record_visit` (an after_request hook) keeps two
Redis sets per UTC hour: addresses that were served an HTML page while signed out, and addresses that made a
signed-in request. The count is the union of the anonymous sets for the window, less the union of the signed-in
ones.

Privacy: no address is stored. Each is reduced to a keyed hash (HMAC-SHA256 with the app's SECRET_KEY, truncated to
128 bits, in hex),
an IPv6 address to its /64 first, since one client may hold a whole /64. The sets expire an hour after they leave
the window. An onion request has no address of its own (`app.get_ip_address` answers '') and is not counted.

Not counted as visitors: crawlers that say so in their user agent (`app.utils.is_bot`), error responses, and
anything that is not an HTML page (static files, ActivityPub and API JSON, feeds, media).
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import uuid
from datetime import datetime, timedelta

from flask import current_app, request
from flask_login import current_user
from redis import RedisError
from sqlalchemy import text

import app as app_pkg
from app import db
from app.clock import utcnow
from app.utils import is_bot

WINDOW_HOURS = 24
ANON_KEY = 'usage:anon:{hour}'
SIGNED_IN_KEY = 'usage:signed-in:{hour}'
TTL_SECONDS = (WINDOW_HOURS + 1) * 3600   # a bucket outlives the window by an hour, so the window is always whole
DIGEST_BYTES = 16


def hour_bucket(now: datetime) -> str:
    return now.strftime('%Y%m%d%H')


def window_buckets(now: datetime) -> list[str]:
    """The hour `now` is in and the 23 before it: the last 23 to 24 hours, depending on how far into the hour."""
    hour = now.replace(minute=0, second=0, microsecond=0)
    return [hour_bucket(hour - timedelta(hours=offset)) for offset in range(WINDOW_HOURS)]


def address_digest(address: str) -> str | None:
    """The keyed hash stored for `address`; None for no address or one that does not parse."""
    try:
        parsed = ipaddress.ip_address(address.strip())
    except ValueError:
        return None
    if parsed.version == 6:
        if parsed.ipv4_mapped:
            parsed = parsed.ipv4_mapped
        else:
            parsed = ipaddress.ip_network(f'{parsed}/64', strict=False).network_address
    key = current_app.config['SECRET_KEY']
    key = key.encode() if isinstance(key, str) else key
    return hmac.new(key, parsed.packed, hashlib.sha256).hexdigest()[:DIGEST_BYTES * 2]


def counts_as_page_view(response) -> bool:
    if response.status_code >= 400 or response.mimetype != 'text/html':
        return False
    return not is_bot(request.user_agent.string or '')


def record_visit(response):
    """after_request: note the client's address as signed in, or, for an HTML page served signed out, as anonymous.
    A Redis failure is logged and the response goes out as it was."""
    redis = app_pkg.redis_client
    if redis is None:
        return response
    signed_in = current_user.is_authenticated
    if not signed_in and not counts_as_page_view(response):
        return response
    digest = address_digest(app_pkg.get_ip_address())
    if digest is None:
        return response
    key = (SIGNED_IN_KEY if signed_in else ANON_KEY).format(hour=hour_bucket(utcnow()))
    try:
        pipe = redis.pipeline(transaction=False)
        pipe.sadd(key, digest)
        pipe.expire(key, TTL_SECONDS)
        pipe.execute()
    except RedisError as e:
        current_app.logger.warning(f'usage stats: could not record a visit: {e}')
    return response


def anonymous_visitors_24h(now: datetime | None = None) -> int | None:
    """Unique anonymous addresses in the window, or None when Redis cannot say."""
    redis = app_pkg.redis_client
    if redis is None:
        return None
    buckets = window_buckets(now or utcnow())
    anon = f'usage:tmp:{uuid.uuid4().hex}:anon'
    signed_in = f'usage:tmp:{uuid.uuid4().hex}:signed-in'
    try:
        pipe = redis.pipeline(transaction=True)
        pipe.sunionstore(anon, [ANON_KEY.format(hour=bucket) for bucket in buckets])
        pipe.sunionstore(signed_in, [SIGNED_IN_KEY.format(hour=bucket) for bucket in buckets])
        pipe.sdiffstore(anon, [anon, signed_in])
        pipe.delete(anon, signed_in)
        return int(pipe.execute()[2])
    except RedisError as e:
        current_app.logger.warning(f'usage stats: could not count anonymous visitors: {e}')
        return None


def users_seen_24h() -> int:
    """Local accounts, on every domain this instance hosts, that were active in the last 24 hours."""
    return db.session.execute(text(
        'SELECT COUNT(*) FROM "user" WHERE last_seen >= :since AND ap_id IS NULL '
        'AND banned IS FALSE AND deleted IS FALSE'),
        {'since': utcnow() - timedelta(hours=WINDOW_HOURS)}).scalar()
