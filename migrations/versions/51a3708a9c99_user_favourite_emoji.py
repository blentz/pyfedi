"""user_favourite_emoji: a member's favourite custom emoji, shown first in their reaction picker (spec
2026-12-10-favourite-emoji-design.md)

Revision ID: 51a3708a9c99
Revises: a7d3e9f1c5b8
Create Date: 2026-12-10 23:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '51a3708a9c99'
down_revision = 'a7d3e9f1c5b8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_favourite_emoji',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('emoji_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['emoji_id'], ['emoji.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'emoji_id', name='uq_user_favourite_emoji'),
    )
    with op.batch_alter_table('user_favourite_emoji', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_favourite_emoji_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_favourite_emoji_emoji_id'), ['emoji_id'], unique=False)


def downgrade():
    with op.batch_alter_table('user_favourite_emoji', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_favourite_emoji_emoji_id'))
        batch_op.drop_index(batch_op.f('ix_user_favourite_emoji_user_id'))
    op.drop_table('user_favourite_emoji')
