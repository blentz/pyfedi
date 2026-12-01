"""user.home_followed_tags: a person's followed hashtags join their web home feed when they ask (ruling R7)

Revision ID: e7c3a9d1f5b8
Revises: d4b9e1f7a2c3
Create Date: 2026-12-01 14:00:00.000000

One new column, false for everyone, so nobody's home feed changes until they turn it on (spec
2026-11-30-peertube-pixelfed-completion §14.6). The downgrade drops it and the choices made with it.
"""
from alembic import op
import sqlalchemy as sa

revision = 'e7c3a9d1f5b8'
down_revision = 'd4b9e1f7a2c3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user', sa.Column('home_followed_tags', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade():
    op.drop_column('user', 'home_followed_tags')
