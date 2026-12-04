"""The bot challenge for signed-out visitors (`ANOOBIS`): before a page `check_anoobis` guards, a signed-out browser
proves some work once, and gets a signed cookie that lets it through for PASS_MAX_AGE.

Crawlers that rotate through proxy addresses ask for each page from a new address with no cookies, so per-address
rate limits never see them, and they run no script. Each of their requests gets the challenge page instead of the
page they asked for, which costs the server a small template.

The work is the onion forms' proof-of-work (`app.onion_guard.verify_pow`, solved by app/static/js/onion_pow.js's
`solve`): find a nonce for which `sha256(f"{salt}:{nonce}")` starts with `bits` zero bits. Here:

- `/anoobis` serves a challenge `{salt, bits}`, signed with the app's SECRET_KEY under CHALLENGE_SALT and good for
  CHALLENGE_MAX_AGE seconds. `bits` is ANOOBIS_DIFFICULTY_MOBILE for a phone's user agent, else
  ANOOBIS_DIFFICULTY_DESKTOP; the server chooses, so a client cannot ask for the easy one by saying it is a phone
  (it can by sending a phone's user agent, which is the price of not making phones work for minutes).
- `/anoobis/pass` checks the solution and sets COOKIE to a token signed under PASS_SALT, which `passed` checks on
  every guarded page. Until this module, the page set `anoobis3=ok` itself and the guard only asked whether the
  cookie existed, so the work proved nothing and any client could skip it.

A solved challenge can be presented more than once while it is fresh, and a pass cookie can be copied to other
clients: the challenge sorts out clients that run no script and keep no cookies, which is what these crawlers are.

Not challenged: signed-in members, onion visitors (Tor Browser's safer modes turn scripts off, and every onion
visitor shares one address anyway), and the user agents in ALLOWED_AGENTS: fediverse servers fetching a link
preview, search engines and chat apps' previews. A user agent is easy to fake; those that fake one of these get the
page, as without the challenge.
"""
from __future__ import annotations

import re
import time
from hashlib import sha256
from secrets import token_hex
from typing import NamedTuple

from flask import current_app, request
from flask_login import current_user
from itsdangerous import BadData, TimestampSigner, URLSafeTimedSerializer

from app.onion import is_onion_request

COOKIE = 'anoobis3'
CHALLENGE_SALT = 'anoobis-challenge'
PASS_SALT = 'anoobis-pass'
CHALLENGE_MAX_AGE = 600
PASS_MAX_AGE = 30 * 24 * 3600
MAX_BITS = 24          # about 16 million hashes on average, as app.onion_guard.MAX_POW_DIFFICULTY
NONCE_PATTERN = re.compile(r'[0-9A-Za-z]{1,32}')
MAX_TOKEN_LENGTH = 512
MOBILE = re.compile(r'Mobi|Android|iPhone|iPad|iPod|Windows Phone')
ALLOWED_AGENTS = (
    # fediverse software fetching a link preview
    'Mastodon', 'Friendica', 'PieFed', 'Lemmy', 'Misskey', 'Sharkey', 'Iceshrimp', 'Firefish', 'Pleroma', 'Akkoma',
    'GoToSocial', 'Mbin', 'Pixelfed', 'PeerTube', 'Hubzilla', 'Bridgy', 'Synapse', 'Bluesky',
    # search engines
    'Googlebot', 'GoogleOther', 'bingbot', 'Kagibot', 'DuckDuckBot', 'Applebot',
    # link previews in chat and social apps
    'FlipboardProxy', 'Discordbot', 'Slackbot', 'TelegramBot', 'WhatsApp', 'Twitterbot', 'facebookexternalhit',
    'LinkedInBot', 'Iframely',
)


class Challenge(NamedTuple):
    token: str
    salt: str
    bits: int


def _now() -> float:
    return time.time()


class _ClockSigner(TimestampSigner):
    """Token timestamps on `_now`, so a test that moves it moves token ages too."""

    def get_timestamp(self) -> int:
        return int(_now())


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=salt, signer=_ClockSigner)


def _load(salt: str, token, max_age: int):
    """The signed body of `token`, or None for anything not signed here under `salt` within `max_age`."""
    if not isinstance(token, str) or len(token) > MAX_TOKEN_LENGTH:
        return None
    try:
        return _serializer(salt).loads(token, max_age=max_age)
    except BadData:
        return None


def leading_zero_bits(digest: bytes) -> int:
    return len(digest) * 8 - int.from_bytes(digest, 'big').bit_length()


def difficulty() -> int:
    """The bits asked of this request's browser: ANOOBIS_DIFFICULTY_MOBILE for a phone, else _DESKTOP, in 0..MAX_BITS."""
    key = 'ANOOBIS_DIFFICULTY_MOBILE' if MOBILE.search(request.user_agent.string or '') else 'ANOOBIS_DIFFICULTY_DESKTOP'
    return min(max(int(current_app.config[key]), 0), MAX_BITS)


def issue_challenge() -> Challenge:
    salt, bits = token_hex(16), difficulty()
    return Challenge(_serializer(CHALLENGE_SALT).dumps({'salt': salt, 'bits': bits}), salt, bits)


def verify(token, nonce) -> bool:
    """Whether `nonce` solves `token`: signed here, at most CHALLENGE_MAX_AGE old, no easier than this browser would be
    asked now, and `sha256(f"{salt}:{nonce}")` with at least its bits of leading zeros."""
    body = _load(CHALLENGE_SALT, token, CHALLENGE_MAX_AGE)
    if not isinstance(nonce, str) or not NONCE_PATTERN.fullmatch(nonce):
        return False
    if not (isinstance(body, dict) and isinstance(body.get('salt'), str) and type(body.get('bits')) is int):
        return False
    salt, bits = body['salt'], body['bits']
    return bits >= difficulty() and leading_zero_bits(sha256(f'{salt}:{nonce}'.encode()).digest()) >= bits


def pass_token() -> str:
    return _serializer(PASS_SALT).dumps(1)


def passed() -> bool:
    """Whether this request carries a pass cookie signed here within PASS_MAX_AGE."""
    return _load(PASS_SALT, request.cookies.get(COOKIE), PASS_MAX_AGE) == 1


def allowed_agent(user_agent: str) -> bool:
    return any(name in user_agent for name in ALLOWED_AGENTS)


def challenge_needed() -> bool:
    """Whether this request is sent to the challenge instead of the page it asked for."""
    if not current_app.config['ANOOBIS'] or not current_user.is_anonymous:
        return False
    if is_onion_request() or allowed_agent(request.user_agent.string or ''):
        return False
    return not passed()
