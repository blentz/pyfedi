"""domain_config: which UI a domain shows by default, and whether it offers the modern one (modern UI P0)

The first domain's row takes 'classic' and does not offer the modern UI, so nothing changes until an admin turns it on.
A sister's row stays NULL and inherits both, as every other setting does.

Revision ID: a3f7c1e9d2b4
Revises: c4a9e2f7b6d1
Create Date: 2026-11-30 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'a3f7c1e9d2b4'
down_revision = 'c4a9e2f7b6d1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('default_ui', sa.String(length=10), nullable=True))
    op.add_column('domain_config', sa.Column('offer_modern_ui', sa.Boolean(), nullable=True))
    op.get_bind().execute(sa.text("UPDATE domain_config SET default_ui = 'classic', offer_modern_ui = false "
                                  "WHERE site_domain_id IS NULL"))


def downgrade():
    op.drop_column('domain_config', 'offer_modern_ui')
    op.drop_column('domain_config', 'default_ui')
