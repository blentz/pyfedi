"""media_caption: a video's or an episode's caption tracks, cleaned WebVTT (modern UI P3, Q12)

Revision ID: f1a8c3e6b2d9
Revises: e7b1c5d3a9f4
Create Date: 2026-12-01 00:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'f1a8c3e6b2d9'
down_revision = 'e7b1c5d3a9f4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'media_caption',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('post_id', sa.Integer(), nullable=False),
        sa.Column('language', sa.String(length=16), nullable=False),
        sa.Column('label', sa.String(length=64), nullable=False),
        sa.Column('source', sa.String(length=16), server_default='uploaded', nullable=False),
        sa.Column('vtt', sa.Text(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['post_id'], ['post.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_media_caption_post_id', 'media_caption', ['post_id'])
    op.create_index('ix_media_caption_user_id', 'media_caption', ['user_id'])


def downgrade():
    op.drop_index('ix_media_caption_user_id', table_name='media_caption')
    op.drop_index('ix_media_caption_post_id', table_name='media_caption')
    op.drop_table('media_caption')
