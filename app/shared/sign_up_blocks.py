"""The addresses and e-mail domains an admin refuses (owner instruction 2026-11-30: Mastodon's `ip_blocks`,
`email_domain_blocks` and `canonical_email_blocks`), for the admin's sign-up blocks page and every API.

- **IP blocks** are PieFed's IP bans (`IpBan`), which a ban with "ban IP address" makes too. One blocks a single
  address: an account cannot be made from it (one made is banned at once) and nobody signs in from it
  (`app.utils.user_ip_banned`, which the logins and sign-ups ask).
- **E-mail domain blocks** (`EmailDomainBlock`) refuse an address at that domain or under it.
- **E-mail address blocks** (`CanonicalEmailBlock`) refuse one address in every spelling that reaches the same box:
  lower case, with dots and anything after a `+` taken out of its local part, kept only as a SHA-256 digest, as
  Mastodon keeps them.

An address refused by either is refused at sign-up (the web form, every API, connected-account sign-up), when an
account changes its address, and at sign-in; the first account never is (as a ban never stops it). Managing them is
'manage blocklists', which reaches every domain (these lists do), and nobody may block their own address."""
import hashlib
import ipaddress
import re

from flask_babel import _
from app import cache, db
from app.models import CanonicalEmailBlock, EmailDomainBlock, IpBan, User
from app.permissions import user_access
from app.utils import add_to_modlog, banned_ip_addresses

PERMISSION = 'manage blocklists'
COMMENT_MAX = 150   # IpBan.notes
_HASH = re.compile(r'^[0-9a-f]{64}$')
_LABEL = re.compile(r'^(?!-)[a-z0-9-]{1,63}(?<!-)$')


def normalised_domain(raw) -> str | None:
    """One e-mail domain of two labels or more, lower case and in its ASCII (IDNA) form; None for anything else."""
    if not isinstance(raw, str):
        return None
    domain = raw.strip().lower().rstrip('.')
    try:
        domain = domain.encode('idna').decode('ascii')
    except UnicodeError:
        return None
    labels = domain.split('.')
    if len(labels) < 2 or len(domain) > 253 or not all(_LABEL.match(label) for label in labels):
        return None
    return domain


class BlockRefused(Exception):
    """Why a block cannot be made, worded for the person asking."""


def may_manage(actor: User) -> bool:
    return user_access(PERMISSION, actor.id)


# Matching -----------------------------------------------------------------------------------------------------------

def _split(address) -> tuple[str, str] | None:
    if not isinstance(address, str) or address.count('@') != 1:
        return None
    local, domain = address.strip().lower().split('@')
    return (local, domain.rstrip('.')) if local and domain else None


def canonical_email(address) -> str | None:
    """The address every spelling of `address` reaches, as Mastodon canonicalises it; None for no address."""
    parts = _split(address)
    if parts is None:
        return None
    local, domain = parts
    return f"{local.split('+', 1)[0].replace('.', '')}@{domain}"


def canonical_hash(address) -> str | None:
    canonical = canonical_email(address)
    return hashlib.sha256(canonical.encode()).hexdigest() if canonical else None


def _domain_and_parents(domain: str) -> list[str]:
    labels = domain.split('.')
    return ['.'.join(labels[index:]) for index in range(len(labels))]


def email_blocked(address) -> bool:
    """Whether an admin refuses `address`, by its domain (or a domain above it) or by the address itself."""
    parts = _split(address)
    if parts is None:
        return False
    if EmailDomainBlock.query.filter(EmailDomainBlock.domain.in_(_domain_and_parents(parts[1]))).first() is not None:
        return True
    return CanonicalEmailBlock.query.filter_by(canonical_email_hash=canonical_hash(address)).first() is not None


def user_email_blocked(user: User) -> bool:
    """Whether `user` may not sign in because of their address; never the first account."""
    return not user.is_ban_exempt() and email_blocked(user.email)


# IP blocks ----------------------------------------------------------------------------------------------------------

def normalised_ip(raw) -> str | None:
    """One address, from `192.0.2.7`, `192.0.2.7/32` or the IPv6 forms; None for anything else (a wider range: an
    IP ban matches one address)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        network = ipaddress.ip_network(raw.strip(), strict=False)
    except ValueError:
        return None
    if network.num_addresses != 1:
        return None
    return str(network.network_address)


def _forget_ip_cache():
    cache.delete_memoized(banned_ip_addresses)


def add_ip_block(actor: User, raw_ip, comment: str = '', own_ip: str | None = None) -> IpBan:
    ip = normalised_ip(raw_ip)
    if ip is None:
        raise BlockRefused(_('Give one address: PieFed blocks single addresses'))
    if own_ip is not None and normalised_ip(own_ip) == ip:
        raise BlockRefused(_('That is the address you are using'))
    if IpBan.query.filter_by(ip_address=ip).first() is not None:
        raise BlockRefused(_('That address is blocked already'))
    block = IpBan(ip_address=ip, notes=(comment or '').strip()[:COMMENT_MAX])
    db.session.add(block)
    db.session.commit()
    _forget_ip_cache()
    add_to_modlog('add_ip_block', actor=actor, reason=block.notes or '', link_text=ip)
    return block


def update_ip_block(actor: User, block: IpBan, comment: str) -> IpBan:
    block.notes = (comment or '').strip()[:COMMENT_MAX]
    db.session.commit()
    return block


def remove_ip_block(actor: User, block: IpBan) -> None:
    ip = block.ip_address
    db.session.delete(block)
    db.session.commit()
    _forget_ip_cache()
    add_to_modlog('remove_ip_block', actor=actor, link_text=ip or '')


# E-mail blocks ------------------------------------------------------------------------------------------------------

def add_email_domain_block(actor: User, raw_domain) -> EmailDomainBlock:
    domain = normalised_domain(raw_domain)
    if domain is None:
        raise BlockRefused(_('Give one domain'))
    own = _split(actor.email or '')
    if own is not None and domain in _domain_and_parents(own[1]):
        raise BlockRefused(_('Your own address is at that domain'))
    if EmailDomainBlock.query.filter_by(domain=domain).first() is not None:
        raise BlockRefused(_('That domain is blocked already'))
    block = EmailDomainBlock(domain=domain)
    db.session.add(block)
    db.session.commit()
    add_to_modlog('add_email_domain_block', actor=actor, link_text=domain)
    return block


def remove_email_domain_block(actor: User, block: EmailDomainBlock) -> None:
    domain = block.domain
    db.session.delete(block)
    db.session.commit()
    add_to_modlog('remove_email_domain_block', actor=actor, link_text=domain)


def add_email_block(actor: User, email=None, digest=None) -> CanonicalEmailBlock:
    """A block of the address `email`, or of the address whose canonical digest is `digest`."""
    if email:
        digest = canonical_hash(email)
        if digest is None:
            raise BlockRefused(_('Give one e-mail address'))
    elif not (isinstance(digest, str) and _HASH.match(digest.strip().lower())):
        raise BlockRefused(_('Give an e-mail address or its canonical digest'))
    digest = digest.strip().lower()
    if digest == canonical_hash(actor.email or ''):
        raise BlockRefused(_('That is your own address'))
    if CanonicalEmailBlock.query.filter_by(canonical_email_hash=digest).first() is not None:
        raise BlockRefused(_('That address is blocked already'))
    block = CanonicalEmailBlock(canonical_email_hash=digest)
    db.session.add(block)
    db.session.commit()
    add_to_modlog('add_email_block', actor=actor, link_text=digest[:12])
    return block


def remove_email_block(actor: User, block: CanonicalEmailBlock) -> None:
    digest = block.canonical_email_hash
    db.session.delete(block)
    db.session.commit()
    add_to_modlog('remove_email_block', actor=actor, link_text=digest[:12])


def email_blocks_matching(address) -> list[CanonicalEmailBlock]:
    digest = canonical_hash(address)
    return CanonicalEmailBlock.query.filter_by(canonical_email_hash=digest).all() if digest else []

