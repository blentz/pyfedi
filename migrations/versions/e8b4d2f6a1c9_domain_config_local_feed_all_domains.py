"""domain_config.local_feed_all_domains: whether a domain's "this server" feeds list every hosted domain's content

The first domain's row takes false, so each domain's Local feeds keep listing its own content until an admin widens
them. A sister's row stays NULL and inherits the first domain's (MT3). The downgrade drops the column.

Revision ID: e8b4d2f6a1c9
Revises: c7e2a9f4b1d3
Create Date: 2026-12-04 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e8b4d2f6a1c9'
down_revision = 'c7e2a9f4b1d3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('local_feed_all_domains', sa.Boolean(), nullable=True))
    op.get_bind().execute(sa.text('UPDATE domain_config SET local_feed_all_domains = false '
                                  'WHERE site_domain_id IS NULL'))


def downgrade():
    op.drop_column('domain_config', 'local_feed_all_domains')
