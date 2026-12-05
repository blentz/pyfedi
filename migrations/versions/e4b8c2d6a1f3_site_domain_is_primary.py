"""site_domain.is_default becomes is_primary: the domain the site federates as is its primary domain, and "default"
now names the domain whose configuration every other domain inherits (spec 2026-12-05-default-domain-design.md)

Revision ID: e4b8c2d6a1f3
Revises: f3a7c1e9d5b2
Create Date: 2026-12-05 18:00:00.000000

"""
from alembic import op


revision = 'e4b8c2d6a1f3'
down_revision = 'f3a7c1e9d5b2'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('site_domain', 'is_default', new_column_name='is_primary')
    op.execute('ALTER INDEX ix_site_domain_one_default RENAME TO ix_site_domain_one_primary')


def downgrade():
    op.execute('ALTER INDEX ix_site_domain_one_primary RENAME TO ix_site_domain_one_default')
    op.alter_column('site_domain', 'is_primary', new_column_name='is_default')
