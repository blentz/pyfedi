"""Times as RFC 3339 strings in UTC ending in Z, the form the Lemmy, PieFed and Mastodon APIs and ActivityPub use."""
from datetime import datetime, timezone


def utc_z(moment: datetime, timespec: str = 'auto') -> str:
    """`moment` as RFC 3339 in UTC with a Z. A naive time is UTC, as PieFed stores them; an aware one is converted, so
    it can never come out as the invalid '+00:00Z' that isoformat() + 'Z' makes of it. `timespec` is isoformat's:
    'microseconds' for the six digits Lemmy sends, 'auto' (the default) to leave them out when they are zero."""
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment.isoformat(timespec=timespec) + 'Z'
