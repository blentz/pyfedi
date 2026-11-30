"""token_set: the modern UI's design token sets, a domain's, a community's or a user's (modern UI P0 task 6)

Revision ID: c5f9e3a1b7d2
Revises: b4e8d2f0a3c5
Create Date: 2026-11-30 12:10:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'c5f9e3a1b7d2'
down_revision = 'b4e8d2f0a3c5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'token_set',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('owner_kind', sa.String(length=10), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('published', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('owner_kind', 'owner_id', name='uq_token_set_owner'),
    )


def downgrade():
    op.drop_table('token_set')
