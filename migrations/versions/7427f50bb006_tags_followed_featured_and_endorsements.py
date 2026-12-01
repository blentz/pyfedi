"""followed_tag, featured_tag, endorsement: a person's followed and featured hashtags and featured accounts (ruling R7)

Revision ID: 7427f50bb006
Revises: bdd8ca197bc6
Create Date: 2026-11-30 18:00:00.000000

New tables only: nothing existing changes, so the upgrade loses nothing. The downgrade drops what was made since.
"""
from alembic import op
import sqlalchemy as sa

revision = '7427f50bb006'
down_revision = 'bdd8ca197bc6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('followed_tag',
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.Column('tag_id', sa.Integer(), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['tag_id'], ['tag.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('user_id', 'tag_id'))
    op.create_index('ix_followed_tag_tag_id', 'followed_tag', ['tag_id'], unique=False)
    op.create_table('featured_tag',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.Column('tag_id', sa.Integer(), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['tag_id'], ['tag.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('user_id', 'tag_id', name='uq_featured_tag_pair'))
    op.create_index('ix_featured_tag_user_id', 'featured_tag', ['user_id'], unique=False)
    op.create_index('ix_featured_tag_tag_id', 'featured_tag', ['tag_id'], unique=False)
    op.create_table('endorsement',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.Column('target_id', sa.Integer(), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['target_id'], ['user.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('user_id', 'target_id', name='uq_endorsement_pair'))
    op.create_index('ix_endorsement_user_id', 'endorsement', ['user_id'], unique=False)
    op.create_index('ix_endorsement_target_id', 'endorsement', ['target_id'], unique=False)


def downgrade():
    op.drop_index('ix_endorsement_target_id', table_name='endorsement')
    op.drop_index('ix_endorsement_user_id', table_name='endorsement')
    op.drop_table('endorsement')
    op.drop_index('ix_featured_tag_tag_id', table_name='featured_tag')
    op.drop_index('ix_featured_tag_user_id', table_name='featured_tag')
    op.drop_table('featured_tag')
    op.drop_index('ix_followed_tag_tag_id', table_name='followed_tag')
    op.drop_table('followed_tag')
