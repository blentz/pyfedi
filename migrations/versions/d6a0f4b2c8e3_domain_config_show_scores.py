"""domain_config: whether modern pages show scores always or only after the member votes (modern UI P1, MU23)

The first domain's row takes 'always', as the classic UI shows them, so nothing changes until an admin chooses
otherwise. A sister's row stays NULL and inherits it.

Revision ID: d6a0f4b2c8e3
Revises: c5f9e3a1b7d2
Create Date: 2026-11-30 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd6a0f4b2c8e3'
down_revision = 'c5f9e3a1b7d2'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('show_scores', sa.String(length=12), nullable=True))
    op.get_bind().execute(sa.text("UPDATE domain_config SET show_scores = 'always' WHERE site_domain_id IS NULL"))


def downgrade():
    op.drop_column('domain_config', 'show_scores')
