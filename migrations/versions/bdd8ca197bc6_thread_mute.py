"""thread_mute: a person's mute of one post's thread (ruling R4, Mastodon's conversation mute)

Revision ID: bdd8ca197bc6
Revises: c4a9e2f7b6d1
Create Date: 2026-11-30 12:00:00.000000

A new table only: nothing existing changes, so the upgrade loses nothing. The downgrade drops the mutes made since.
"""
from alembic import op
import sqlalchemy as sa

revision = 'bdd8ca197bc6'
down_revision = 'c4a9e2f7b6d1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('thread_mute',
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.Column('post_id', sa.Integer(), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['post_id'], ['post.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('user_id', 'post_id'))
    op.create_index('ix_thread_mute_post_id', 'thread_mute', ['post_id'], unique=False)


def downgrade():
    op.drop_index('ix_thread_mute_post_id', table_name='thread_mute')
    op.drop_table('thread_mute')
