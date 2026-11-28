"""file: remember that our resizer could not copy a peer's image

Revision ID: b7d2e4a6c813
Revises: a5c1e7f3b902
Create Date: 2026-11-28 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'b7d2e4a6c813'
down_revision = 'a5c1e7f3b902'
branch_labels = None
depends_on = None


def upgrade():
    # feeds stop loading a peer's original at full size once we know we have no copy of it (usability L1)
    op.add_column('file', sa.Column('local_copy_failed', sa.Boolean(), nullable=False, server_default='false'))


def downgrade():
    op.drop_column('file', 'local_copy_failed')
