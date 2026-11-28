"""domain_config: which check registration asks for, the image captcha or the proof-of-work (usability A11)

The first domain's row takes 'image', what registration asked before, so nothing changes until an admin picks the
proof-of-work. A sister's row stays NULL and inherits it, as every other setting does.

Revision ID: d5e8b3f1a7c4
Revises: b7d2e4a6c813
Create Date: 2026-11-28 20:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd5e8b3f1a7c4'
down_revision = 'b7d2e4a6c813'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('domain_config', sa.Column('captcha_kind', sa.String(length=20), nullable=True))
    op.get_bind().execute(sa.text("UPDATE domain_config SET captcha_kind = 'image' WHERE site_domain_id IS NULL"))


def downgrade():
    op.drop_column('domain_config', 'captcha_kind')
