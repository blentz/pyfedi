"""domain_config.join_url: where the modern interface's Join goes, '' for PieFed's own sign-up

Revision ID: c7e2a9f4b1d3
Revises: a3f9c1e7d2b4
Create Date: 2026-12-02 02:00:00.000000

One new column, NULL everywhere: the first domain's NULL or '' is PieFed's sign-up (the instance chooser), a sister
domain's NULL the first domain's link (MT3). The downgrade drops it and the links with it.
"""
from alembic import op
import sqlalchemy as sa

revision = 'c7e2a9f4b1d3'
down_revision = 'a3f9c1e7d2b4'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('join_url', sa.String(length=256), nullable=True))


def downgrade():
    op.drop_column('domain_config', 'join_url')
