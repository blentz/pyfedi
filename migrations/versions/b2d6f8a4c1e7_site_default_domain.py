"""site.default_domain_id: the default domain, whose configuration every other domain inherits, is the admin's to
choose (spec 2026-12-05-default-domain-design.md, DD2). NULL, as every site starts, is the primary domain. The index
that allows one configuration row with no domain is named for the default domain.

Revision ID: b2d6f8a4c1e7
Revises: e4b8c2d6a1f3
Create Date: 2026-12-05 20:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'b2d6f8a4c1e7'
down_revision = 'e4b8c2d6a1f3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('site', sa.Column('default_domain_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_site_default_domain_id', 'site', 'site_domain', ['default_domain_id'], ['id'])
    op.execute('ALTER INDEX ix_domain_config_first RENAME TO ix_domain_config_default')


def downgrade():
    # A site whose default is not its primary domain cannot go back: the row with no domain is the chosen domain's
    connection = op.get_bind()
    if connection.execute(sa.text('SELECT 1 FROM site WHERE default_domain_id IS NOT NULL')).first() is not None:
        raise RuntimeError('The default domain is not the primary domain: make the primary domain the default again '
                           '(Admin > Domains) before downgrading.')
    op.execute('ALTER INDEX ix_domain_config_default RENAME TO ix_domain_config_first')
    op.drop_constraint('fk_site_default_domain_id', 'site', type_='foreignkey')
    op.drop_column('site', 'default_domain_id')
