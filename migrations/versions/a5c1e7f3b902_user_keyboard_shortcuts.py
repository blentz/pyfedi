"""user: single-key keyboard shortcuts can be turned off

Revision ID: a5c1e7f3b902
Revises: f2b7c9d4e1a6
Create Date: 2026-11-28 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'a5c1e7f3b902'
down_revision = 'f2b7c9d4e1a6'
branch_labels = None
depends_on = None


def upgrade():
    # WCAG 2.1.4: shortcuts made of one character key need a way to turn them off; on for everyone as before
    op.add_column('user', sa.Column('keyboard_shortcuts', sa.Boolean(), nullable=False, server_default='true'))


def downgrade():
    op.drop_column('user', 'keyboard_shortcuts')
