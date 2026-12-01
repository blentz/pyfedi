"""post.site_hidden_at, site_hidden_by, site_hidden_reason: a post hidden from every reader without being deleted

Revision ID: c2e8f4a6b9d1
Revises: 8b2d5f7e3c41
Create Date: 2026-12-01 09:00:00.000000

PeerTube's video blacklist, in PieFed's terms (spec 2026-11-30-peertube-pixelfed-completion §14.1): a moderator holding
'remove and restore content' hides a post from every read without deleting it, and can show it again. Three new nullable
columns, null for every existing post (none was hidden this way), and a partial index of the hidden ones. The downgrade
drops them, and every post hidden since then is shown again.
"""
from alembic import op
import sqlalchemy as sa

revision = 'c2e8f4a6b9d1'
down_revision = '8b2d5f7e3c41'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('post', sa.Column('site_hidden_at', sa.DateTime(), nullable=True))
    op.add_column('post', sa.Column('site_hidden_by', sa.Integer(), nullable=True))
    op.add_column('post', sa.Column('site_hidden_reason', sa.Text(), nullable=True))
    op.create_foreign_key('fk_post_site_hidden_by', 'post', 'user', ['site_hidden_by'], ['id'], ondelete='SET NULL')
    op.create_index('ix_post_site_hidden_at', 'post', ['site_hidden_at'], unique=False,
                    postgresql_where=sa.text('site_hidden_at IS NOT NULL'))


def downgrade():
    op.drop_index('ix_post_site_hidden_at', table_name='post')
    op.drop_constraint('fk_post_site_hidden_by', 'post', type_='foreignkey')
    op.drop_column('post', 'site_hidden_reason')
    op.drop_column('post', 'site_hidden_by')
    op.drop_column('post', 'site_hidden_at')
