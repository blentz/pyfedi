"""user.timeline_seen_at: when the member last saw the top of their Following timeline, for its "You're caught up"
divider (modern UI P2, idea 19). NULL until they first open it.

Revision ID: e7b1c5d3a9f4
Revises: d6a0f4b2c8e3
Create Date: 2026-11-30 22:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e7b1c5d3a9f4'
down_revision = 'd6a0f4b2c8e3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user', sa.Column('timeline_seen_at', sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column('user', 'timeline_seen_at')
