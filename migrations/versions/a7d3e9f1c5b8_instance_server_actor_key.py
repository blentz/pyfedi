"""instance.server_actor_id, server_actor_public_key, server_actor_key_at: a peer server's own actor and its key, so
secure mode can tell a fetch it signed (spec 2026-12-10-secure-mode-instance-signers-design.md)

Revision ID: a7d3e9f1c5b8
Revises: f7c3a9e5b1d4
Create Date: 2026-12-10 01:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'a7d3e9f1c5b8'
down_revision = 'f7c3a9e5b1d4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('instance', schema=None) as batch_op:
        batch_op.add_column(sa.Column('server_actor_id', sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column('server_actor_public_key', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('server_actor_key_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('instance', schema=None) as batch_op:
        batch_op.drop_column('server_actor_key_at')
        batch_op.drop_column('server_actor_public_key')
        batch_op.drop_column('server_actor_id')
