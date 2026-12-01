"""The customizer (modern UI spec §8, MU6; plan P6): the separate application that edits token sets through this
site's API. One admin setting names it, `customizer_url`: an https origin. Unset, nothing links to it and no preview
may be framed by anyone.

The value is checked when it is saved and again when it is read, so a value stored some other way never reaches a
header or a link unless it is a plain origin.
"""
from __future__ import annotations

from urllib.parse import urlencode, urlsplit

SETTING = 'customizer_url'


def origin_of(value) -> str | None:
    """`value` as an https origin (scheme, host, optional port; nothing else), or None when it is not one."""
    if not isinstance(value, str) or not value.isascii() or any(char in value for char in ' \t\r\n;,\'"<>\\'):
        return None
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or \
            parts.path not in ('', '/') or parts.query or parts.fragment:
        return None
    return f'https://{parts.hostname.lower()}{f":{port}" if port else ""}'


def customizer_origin() -> str | None:
    from app.utils import get_setting
    return origin_of(get_setting(SETTING, ''))


def customize_link(kind: str, owner_id: int) -> str | None:
    """Where "Customize" goes for owner (`kind`, `owner_id`): the customizer, told which site and which set; None
    when no customizer is set."""
    from app.storefront import storefront_url
    origin = customizer_origin()
    if origin is None:
        return None
    return f'{origin}/?' + urlencode({'site': storefront_url(), 'kind': kind, 'owner': owner_id})
