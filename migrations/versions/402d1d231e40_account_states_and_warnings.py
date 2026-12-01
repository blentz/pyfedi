"""user.login_disabled, user.sensitized, account_warning: an admin's states short of a ban, and warnings

Revision ID: 402d1d231e40
Revises: 7427f50bb006
Create Date: 2026-11-30 20:00:00.000000

Two new user columns, false for every existing row (nobody is disabled or sensitized before an admin says so), and a new
table. The downgrade drops them, and with them the states and warnings made since.
"""
from alembic import op
import sqlalchemy as sa

revision = '402d1d231e40'
down_revision = '7427f50bb006'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user', sa.Column('login_disabled', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('user', sa.Column('sensitized', sa.Boolean(), nullable=False, server_default='false'))
    op.create_table('account_warning',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('target_user_id', sa.Integer(), nullable=False),
                    sa.Column('account_id', sa.Integer(), nullable=True),
                    sa.Column('action', sa.String(length=16), nullable=False),
                    sa.Column('text', sa.Text(), server_default='', nullable=False),
                    sa.Column('report_id', sa.Integer(), nullable=True),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.ForeignKeyConstraint(['target_user_id'], ['user.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['account_id'], ['user.id'], ondelete='SET NULL'),
                    sa.ForeignKeyConstraint(['report_id'], ['report.id'], ondelete='SET NULL'),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_account_warning_target_user_id', 'account_warning', ['target_user_id'], unique=False)
    op.create_index('ix_account_warning_account_id', 'account_warning', ['account_id'], unique=False)
    op.create_index('ix_account_warning_report_id', 'account_warning', ['report_id'], unique=False)


def downgrade():
    op.drop_index('ix_account_warning_report_id', table_name='account_warning')
    op.drop_index('ix_account_warning_account_id', table_name='account_warning')
    op.drop_index('ix_account_warning_target_user_id', table_name='account_warning')
    op.drop_table('account_warning')
    op.drop_column('user', 'sensitized')
    op.drop_column('user', 'login_disabled')
