"""user.ui: the UI a member chose, '' for the domain's default (modern UI P0)

Revision ID: b4e8d2f0a3c5
Revises: a3f7c1e9d2b4
Create Date: 2026-11-30 12:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'b4e8d2f0a3c5'
down_revision = 'a3f7c1e9d2b4'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user', sa.Column('ui', sa.String(length=10), nullable=False, server_default=''))


def downgrade():
    op.drop_column('user', 'ui')
