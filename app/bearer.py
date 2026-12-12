"""The token an `Authorization: Bearer` header carries (RFC 6750 §2.1), read one way everywhere: the OAuth routes,
the alpha API's JWT, the streaming server and Pixelfed's sign-up all take it from here."""


def bearer_credentials(header: str | None) -> str | None:
    """The token in `header`, or None when it carries no Bearer token. RFC 9110 §11.1: the auth-scheme is
    case-insensitive, and the credentials follow it after one or more spaces, as Mastodon's Doorkeeper reads it
    (/^Bearer /i). The scheme is compared as ASCII, so a look-alike letter makes no Bearer header."""
    scheme, _space, credentials = (header or '').partition(' ')
    if not (scheme.isascii() and scheme.lower() == 'bearer'):
        return None
    return credentials.strip(' ') or None
