"""report.deleted_at, report.deleted_by: a report deleted from the queue is kept as evidence

Revision ID: 8b2d5f7e3c41
Revises: 6d1a8f4c2e95
Create Date: 2026-12-01 00:30:00.000000

Two new nullable columns, null for every existing report (none was ever deleted this way). The downgrade drops them;
a report deleted since then comes back into the lists.
"""
from alembic import op
import sqlalchemy as sa

revision = '8b2d5f7e3c41'
down_revision = '6d1a8f4c2e95'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('report', sa.Column('deleted_at', sa.DateTime(), nullable=True))
    op.add_column('report', sa.Column('deleted_by', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_report_deleted_by', 'report', 'user', ['deleted_by'], ['id'], ondelete='SET NULL')
    op.create_index('ix_report_deleted_at', 'report', ['deleted_at'], unique=False)


def downgrade():
    op.drop_index('ix_report_deleted_at', table_name='report')
    op.drop_constraint('fk_report_deleted_by', 'report', type_='foreignkey')
    op.drop_column('report', 'deleted_by')
    op.drop_column('report', 'deleted_at')
