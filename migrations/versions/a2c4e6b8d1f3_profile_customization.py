"""profile customization (modern UI P4): ordered and verified fields, pinned posts, the featured section, and the
profile's style and a viewer's layout override

Revision ID: a2c4e6b8d1f3
Revises: f1a8c3e6b2d9
Create Date: 2026-12-01 03:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'a2c4e6b8d1f3'
down_revision = 'f1a8c3e6b2d9'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user_extra_field', sa.Column('position', sa.Integer(), server_default='0', nullable=False))
    op.add_column('user_extra_field', sa.Column('verified_at', sa.DateTime(), nullable=True))
    op.add_column('user_extra_field', sa.Column('checked_at', sa.DateTime(), nullable=True))
    op.add_column('user', sa.Column('profile_style', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('user', sa.Column('profiles_layout', sa.String(length=12), server_default='', nullable=False))
    op.create_table(
        'profile_pin',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('post_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['post_id'], ['post.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'post_id', name='uq_profile_pin_user_post'),
    )
    op.create_index('ix_profile_pin_user_id', 'profile_pin', ['user_id'])
    op.create_index('ix_profile_pin_post_id', 'profile_pin', ['post_id'])
    op.create_table(
        'profile_feature',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), server_default='0', nullable=False),
        sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('target_id', sa.Integer(), nullable=True),
        sa.Column('url', sa.String(length=1024), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_profile_feature_user_id', 'profile_feature', ['user_id'])


def downgrade():
    op.drop_index('ix_profile_feature_user_id', table_name='profile_feature')
    op.drop_table('profile_feature')
    op.drop_index('ix_profile_pin_post_id', table_name='profile_pin')
    op.drop_index('ix_profile_pin_user_id', table_name='profile_pin')
    op.drop_table('profile_pin')
    op.drop_column('user', 'profiles_layout')
    op.drop_column('user', 'profile_style')
    op.drop_column('user_extra_field', 'checked_at')
    op.drop_column('user_extra_field', 'verified_at')
    op.drop_column('user_extra_field', 'position')
