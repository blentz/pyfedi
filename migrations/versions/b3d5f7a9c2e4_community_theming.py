"""community theming (modern UI P5): token set drafts and history, a community's appearance, default sort and mode,
and the admin setting for remote communities' themes

Revision ID: b3d5f7a9c2e4
Revises: a2c4e6b8d1f3
Create Date: 2026-12-01 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'b3d5f7a9c2e4'
down_revision = 'a2c4e6b8d1f3'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('token_set', 'published', existing_type=postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    op.add_column('token_set', sa.Column('draft', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('token_set', sa.Column('draft_updated_at', sa.DateTime(), nullable=True))
    op.add_column('token_set', sa.Column('published_by_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_token_set_published_by', 'token_set', 'user', ['published_by_id'], ['id'],
                          ondelete='SET NULL')
    op.create_table(
        'token_set_version',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('token_set_id', sa.Integer(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('published_at', sa.DateTime(), nullable=False),
        sa.Column('published_by_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['token_set_id'], ['token_set.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['published_by_id'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_set_id', 'version', name='uq_token_set_version'),
    )
    op.add_column('community', sa.Column('appearance', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('community', sa.Column('default_sort', sa.String(length=25), nullable=True))
    op.add_column('community', sa.Column('default_mode', sa.String(length=12), nullable=True))
    op.add_column('site', sa.Column('remote_community_themes', sa.Boolean(), server_default='false', nullable=False))


def downgrade():
    op.drop_column('site', 'remote_community_themes')
    op.drop_column('community', 'default_mode')
    op.drop_column('community', 'default_sort')
    op.drop_column('community', 'appearance')
    op.drop_table('token_set_version')
    op.drop_constraint('fk_token_set_published_by', 'token_set', type_='foreignkey')
    op.drop_column('token_set', 'published_by_id')
    op.drop_column('token_set', 'draft_updated_at')
    op.drop_column('token_set', 'draft')
    op.execute("DELETE FROM token_set WHERE published IS NULL")
    op.alter_column('token_set', 'published', existing_type=postgresql.JSONB(astext_type=sa.Text()), nullable=False)
