"""merged view theme (modern UI P7): which theme a merged community page shows, per domain and name

Revision ID: c4e6a8b0d2f5
Revises: b3d5f7a9c2e4
Create Date: 2026-12-01 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e6a8b0d2f5'
down_revision = 'b3d5f7a9c2e4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'merged_view_theme',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('instance_id', sa.Integer(), nullable=False),
        sa.Column('name_key', sa.String(length=255), nullable=False),
        sa.Column('community_id', sa.Integer(), nullable=True),
        sa.Column('shows_none', sa.Boolean(), server_default='false', nullable=False),
        sa.ForeignKeyConstraint(['community_id'], ['community.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instance_id', 'name_key', name='uq_merged_view_theme'),
    )


def downgrade():
    op.drop_table('merged_view_theme')
