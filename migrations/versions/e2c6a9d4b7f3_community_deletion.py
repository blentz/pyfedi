"""community_deletion: an admin's deletion of a community waits out a grace period (usability D8)

Revision ID: e2c6a9d4b7f3
Revises: d5e8b3f1a7c4
Create Date: 2026-11-29 06:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e2c6a9d4b7f3'
down_revision = 'd5e8b3f1a7c4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'community_deletion',
        sa.Column('community_id', sa.Integer(), sa.ForeignKey('community.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('requested_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
        sa.Column('reason', sa.Text(), nullable=False, server_default=''),
        sa.Column('was_banned', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('due_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_community_deletion_requested_by', 'community_deletion', ['requested_by'])
    op.create_index('ix_community_deletion_due_at', 'community_deletion', ['due_at'])


def downgrade():
    op.drop_index('ix_community_deletion_due_at', table_name='community_deletion')
    op.drop_index('ix_community_deletion_requested_by', table_name='community_deletion')
    op.drop_table('community_deletion')
