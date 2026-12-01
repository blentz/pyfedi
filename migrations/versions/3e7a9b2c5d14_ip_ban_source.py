"""ip_ban.source: who made an IP ban, and so who may lift it

Revision ID: 3e7a9b2c5d14
Revises: 9c4f2e7a1b53
Create Date: 2026-11-30 23:00:00.000000

Every row before this came from a ban (a user ban with "ban IP address", or a banned account's new address), so
each is marked 'ban', the server default; the sign-up blocks page marks its own 'sign_up_block'. The downgrade drops
the column, and with it which rows the blocklists made.
"""
from alembic import op
import sqlalchemy as sa

revision = '3e7a9b2c5d14'
down_revision = '9c4f2e7a1b53'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('ip_ban', sa.Column('source', sa.String(length=16), nullable=False, server_default='ban'))


def downgrade():
    op.drop_column('ip_ban', 'source')
