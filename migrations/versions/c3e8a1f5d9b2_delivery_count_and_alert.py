"""delivery_count and delivery_alert: outbound delivery outcomes per hour, host and status, and the episodes of peers
refusing them (spec 2026-12-10-outbound-delivery-alert-design.md)

Revision ID: c3e8a1f5d9b2
Revises: a7d3e9f1c5b8
Create Date: 2026-12-10 23:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c3e8a1f5d9b2'
down_revision = 'a7d3e9f1c5b8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('delivery_count',
                    sa.Column('hour', sa.DateTime(), nullable=False),
                    sa.Column('host', sa.String(length=256), nullable=False),
                    sa.Column('status', sa.String(length=16), nullable=False),
                    sa.Column('count', sa.Integer(), nullable=False),
                    sa.Column('last_error', sa.String(length=256), nullable=True),
                    sa.PrimaryKeyConstraint('hour', 'host', 'status'))
    op.create_table('delivery_alert',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('scope', sa.String(length=300), nullable=False),
                    sa.Column('opened_at', sa.DateTime(), nullable=False),
                    sa.Column('closed_at', sa.DateTime(), nullable=True),
                    sa.Column('detail', sa.Text(), nullable=True),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_delivery_alert_scope', 'delivery_alert', ['scope'])


def downgrade():
    op.drop_index('ix_delivery_alert_scope', table_name='delivery_alert')
    op.drop_table('delivery_alert')
    op.drop_table('delivery_count')
