"""report.assigned_account_id: the admin who took a report on

Revision ID: 5b8e1c3a9d27
Revises: 402d1d231e40
Create Date: 2026-11-30 21:00:00.000000

A new nullable column, null for every existing report (nobody has taken one on). The downgrade drops it.
"""
from alembic import op
import sqlalchemy as sa

revision = '5b8e1c3a9d27'
down_revision = '402d1d231e40'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('report', sa.Column('assigned_account_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_report_assigned_account', 'report', 'user', ['assigned_account_id'], ['id'],
                          ondelete='SET NULL')
    op.create_index('ix_report_assigned_account_id', 'report', ['assigned_account_id'], unique=False)


def downgrade():
    op.drop_index('ix_report_assigned_account_id', table_name='report')
    op.drop_constraint('fk_report_assigned_account', 'report', type_='foreignkey')
    op.drop_column('report', 'assigned_account_id')
