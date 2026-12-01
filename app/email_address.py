"""One normal form for an e-mail address and an IP address, for every comparison of one with a block
(app.shared.sign_up_blocks, app.models.email_refused, app.utils.user_ip_banned). Pure functions: nothing here reads
the database or the request, so the model layer can use them.

An address's domain is compared in its ASCII (IDNA, punycode) form, lower case, without a trailing dot, so a block
stored for `xn--bcher-kva.example` meets `bücher.example` and the reverse. An IP is compared as `ipaddress` writes
it, an IPv4 address mapped into IPv6 as the IPv4 address it is."""
import hashlib
import ipaddress
import re

_LABEL = re.compile(r'^(?!-)[a-z0-9-]{1,63}(?<!-)$')


def normalised_domain(raw) -> str | None:
    """One domain of two labels or more, lower case and in its ASCII (IDNA) form; None for anything else."""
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


def split_address(address) -> tuple[str, str] | None:
    """(local part in lower case, normalised domain), or None for no address or a domain that cannot be read."""
    if not isinstance(address, str) or address.count('@') != 1:
        return None
    local, domain = address.strip().split('@')
    domain = normalised_domain(domain)
    return (local.lower(), domain) if local and domain else None


def canonical_email(address) -> str | None:
    """The address every spelling of `address` reaches, as Mastodon canonicalises it (dots and a `+` suffix out of the
    local part), its domain normalised; None for no address."""
    parts = split_address(address)
    if parts is None:
        return None
    local, domain = parts
    local = local.split('+', 1)[0].replace('.', '')
    return f'{local}@{domain}' if local else None


def canonical_hash(address) -> str | None:
    canonical = canonical_email(address)
    return hashlib.sha256(canonical.encode()).hexdigest() if canonical else None


def domain_and_parents(domain: str) -> list[str]:
    labels = domain.split('.')
    return ['.'.join(labels[index:]) for index in range(len(labels))]


def normalised_ip(raw) -> str | None:
    """One address, from `192.0.2.7`, `192.0.2.7/32`, an IPv4-mapped IPv6 address or any IPv6 spelling; None for
    anything else (a wider range: an IP ban matches one address)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        network = ipaddress.ip_network(raw.strip(), strict=False)
    except ValueError:
        return None
    if network.num_addresses != 1:
        return None
    address = network.network_address
    mapped = getattr(address, 'ipv4_mapped', None)
    return str(mapped if mapped is not None else address)
