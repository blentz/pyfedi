"""domain_config.taglines: the modern header's taglines, one a line, each page showing one at random

Revision ID: f2c6a8e1b4d7
Revises: e8b4d2f6a1c9
Create Date: 2026-12-05 12:00:00.000000

One new column, NULL everywhere: the first domain's NULL or '' shows no tagline, a sister domain's NULL the first
domain's taglines (MT3). The downgrade drops it and the taglines with it.
"""
from alembic import op
import sqlalchemy as sa

revision = 'f2c6a8e1b4d7'
down_revision = 'e8b4d2f6a1c9'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('taglines', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('domain_config', 'taglines')
