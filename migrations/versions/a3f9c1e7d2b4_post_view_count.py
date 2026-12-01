"""post.view_count: a video's views, counted once a window for each signed-in viewer (app.shared.views)

Revision ID: a3f9c1e7d2b4
Revises: f3b7d9a1c5e8
Create Date: 2026-12-01 18:00:00.000000

One new column, 0 for every post, as no view was counted before (spec 2026-11-30-peertube-pixelfed-completion
§14.11). Who watched is never stored, only the count. The downgrade drops it and the counts with it.
"""
from alembic import op
import sqlalchemy as sa

revision = 'a3f9c1e7d2b4'
down_revision = 'f3b7d9a1c5e8'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('post', sa.Column('view_count', sa.Integer(), server_default='0', nullable=False))


def downgrade():
    op.drop_column('post', 'view_count')
