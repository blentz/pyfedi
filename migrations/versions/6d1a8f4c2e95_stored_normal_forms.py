"""user.email_domain, user.email_canonical_hash, ip_ban.ip: addresses kept in the one normal form

Revision ID: 6d1a8f4c2e95
Revises: 3e7a9b2c5d14
Create Date: 2026-11-30 23:30:00.000000

Three new nullable columns, backfilled for every existing row by the one normaliser the app uses (app.email_address):
an account's address domain (IDNA2008, or leniently for one that does not parse) and canonical digest, and an IP ban's
address. The app keeps them up to date on every change from here. The downgrade drops them.
"""
from alembic import op
import sqlalchemy as sa

from app.email_address import canonical_hash, normalised_ip, stored_domain

revision = '6d1a8f4c2e95'
down_revision = '3e7a9b2c5d14'
branch_labels = None
depends_on = None

BATCH = 1000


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
