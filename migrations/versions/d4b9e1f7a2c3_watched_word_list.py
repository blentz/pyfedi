"""watched_word_list: the server's watched words, each list an automatic tag (PeerTube's watched words)

Revision ID: d4b9e1f7a2c3
Revises: c2e8f4a6b9d1
Create Date: 2026-12-01 10:00:00.000000

A new table, empty (spec 2026-11-30-peertube-pixelfed-completion §14.2). Its words are kept in their one normal form
(app.shared.watched_words.normalised_word). They only tag content for a moderator's review, apart from the site's
blocked phrases, which refuse it. The downgrade drops the table and its lists.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'd4b9e1f7a2c3'
down_revision = 'c2e8f4a6b9d1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'watched_word_list',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('list_name', sa.String(length=100), nullable=False),
        sa.Column('words', postgresql.ARRAY(sa.String(length=100)), nullable=False, server_default='{}'),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['created_by'], ['user.id'], name='fk_watched_word_list_created_by',
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_watched_word_list_list_name', 'watched_word_list', ['list_name'], unique=True)


def downgrade():
    op.drop_index('ix_watched_word_list_list_name', table_name='watched_word_list')
    op.drop_table('watched_word_list')
