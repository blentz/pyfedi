"""user.email_domain, user.email_canonical_hash, ip_ban.ip: addresses kept in the one normal form

Revision ID: 6d1a8f4c2e95
Revises: 3e7a9b2c5d14
Create Date: 2026-11-30 23:30:00.000000

Three new nullable columns, backfilled for every existing row: an account's address domain (IDNA2008, or leniently
for one that does not parse) and canonical digest, and an IP ban's address. The app keeps them up to date on every
change from here (app.email_address). The downgrade drops them.

The backfill's normaliser is a frozen copy of app.email_address as it was when this migration was written, so that
replaying the migration gives the same result whatever the app's code later becomes. A test
(tests/test_migration_frozen_normaliser.py) holds the two equal while they should agree.
"""
import hashlib
import ipaddress
import re

from alembic import op
import idna
import sqlalchemy as sa

revision = '6d1a8f4c2e95'
down_revision = '3e7a9b2c5d14'
branch_labels = None
depends_on = None

BATCH = 1000

# Frozen copy of app.email_address (2026-11-30): do not import the app's, and do not change this one. ---------------

_LABEL = re.compile(r'(?!-)[a-z0-9-]{1,63}(?<!-)')


def _normalised_domain(raw):
    if not isinstance(raw, str):
        return None
    domain = raw.strip().rstrip('.')
    try:
        domain = idna.encode(domain, uts46=True, transitional=False).decode('ascii').lower()
    except (idna.IDNAError, UnicodeError, ValueError):
        return None
    labels = domain.split('.')
    if len(labels) < 2 or len(domain) > 253 or not all(_LABEL.fullmatch(label) for label in labels):
        return None
    return domain


def _parts(address):
    if not isinstance(address, str) or address.count('@') != 1:
        return None
    local, domain = address.strip().split('@')
    return (local, domain) if local and domain.strip() else None


def stored_domain(address):
    if not isinstance(address, str) or '@' not in address:
        return None
    parts = _parts(address)
    domain = _normalised_domain(parts[1]) if parts else None
    if domain is not None:
        return domain
    lenient = address.rsplit('@', 1)[1].strip().lower().rstrip('.')
    return lenient or None


def canonical_hash(address):
    domain = stored_domain(address)
    if domain is None:
        return None
    local = address.rsplit('@', 1)[0].strip().lower().split('+', 1)[0].replace('.', '')
    return hashlib.sha256(f'{local}@{domain}'.encode()).hexdigest() if local else None


def normalised_ip(raw):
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

# --------------------------------------------------------------------------------------------------------------------


def upgrade():
    op.add_column('user', sa.Column('email_domain', sa.String(length=255), nullable=True))
    op.add_column('user', sa.Column('email_canonical_hash', sa.String(length=64), nullable=True))
    op.add_column('ip_ban', sa.Column('ip', sa.String(length=50), nullable=True))
    connection = op.get_bind()
    last = 0
    while True:
        rows = connection.execute(sa.text('SELECT id, email FROM "user" WHERE id > :last AND email IS NOT NULL '
                                          'ORDER BY id LIMIT :batch'), {'last': last, 'batch': BATCH}).fetchall()
        if not rows:
            break
        connection.execute(sa.text('UPDATE "user" SET email_domain = :domain, email_canonical_hash = :digest '
                                   'WHERE id = :id'),
                           [{'id': row.id, 'domain': stored_domain(row.email), 'digest': canonical_hash(row.email)}
                            for row in rows])
        last = rows[-1].id
    bans = connection.execute(sa.text('SELECT id, ip_address FROM ip_ban')).fetchall()
    if bans:
        connection.execute(sa.text('UPDATE ip_ban SET ip = :ip WHERE id = :id'),
                           [{'id': row.id, 'ip': normalised_ip(row.ip_address) or row.ip_address} for row in bans])
    op.create_index('ix_user_email_domain', 'user', ['email_domain'], unique=False)
    op.create_index('ix_user_email_canonical_hash', 'user', ['email_canonical_hash'], unique=False)
    op.create_index('ix_ip_ban_ip', 'ip_ban', ['ip'], unique=False)


def downgrade():
    op.drop_index('ix_ip_ban_ip', table_name='ip_ban')
    op.drop_index('ix_user_email_canonical_hash', table_name='user')
    op.drop_index('ix_user_email_domain', table_name='user')
    op.drop_column('ip_ban', 'ip')
    op.drop_column('user', 'email_canonical_hash')
    op.drop_column('user', 'email_domain')
