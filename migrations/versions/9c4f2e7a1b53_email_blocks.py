"""email_domain_block, canonical_email_block: the e-mail domains and addresses an admin refuses

Revision ID: 9c4f2e7a1b53
Revises: 5b8e1c3a9d27
Create Date: 2026-11-30 22:00:00.000000

New tables only: nothing existing changes. The downgrade drops them and the blocks made since.
"""
from alembic import op
import sqlalchemy as sa

revision = '9c4f2e7a1b53'
down_revision = '5b8e1c3a9d27'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('email_domain_block',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('domain', sa.String(length=255), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('domain'))
    op.create_table('canonical_email_block',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('canonical_email_hash', sa.String(length=64), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('canonical_email_hash'))


def downgrade():
    op.drop_table('canonical_email_block')
    op.drop_table('email_domain_block')
