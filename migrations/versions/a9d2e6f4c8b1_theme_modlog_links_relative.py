"""theme modlog links relative: custom theme entries were stored as '/admin/domains/<id>/themes', which the modlog
wrote as '//admin/…', a link to another host; made relative, as every other modlog link is

Revision ID: a9d2e6f4c8b1
Revises: e8b4d2f6a1c9
Create Date: 2026-12-05 13:00:00.000000

"""
from alembic import op


revision = 'a9d2e6f4c8b1'
down_revision = 'e8b4d2f6a1c9'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE mod_log SET link = substr(link, 2) WHERE link LIKE '/admin/domains/%/themes'")


def downgrade():
    pass   # the relative link is the right one either way
