"""custom theme looks: seed each existing custom theme's modern UI counterpart from its base theme's (custom theme
tokens spec §3.1, CM2)

Revision ID: f3a7c1e9d5b2
Revises: a9d2e6f4c8b1
Create Date: 2026-12-05 12:00:00.000000

"""
import json
import os
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'f3a7c1e9d5b2'
down_revision = 'a9d2e6f4c8b1'
branch_labels = None
depends_on = None

TOKENS = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'tokens')


def base_data(base_theme):
    """The base theme's shipped counterpart, else the modern defaults (as app.tokens.seed.base_data, frozen here)."""
    path = os.path.join(TOKENS, 'classic', f'{base_theme}.tokens.json')
    if not (isinstance(base_theme, str) and base_theme.replace('_', '').replace('-', '').isalnum() and
            os.path.isfile(path)):
        path = os.path.join(TOKENS, 'default.tokens.json')
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def upgrade():
    connection = op.get_bind()
    token_set = sa.table('token_set', sa.column('id', sa.Integer), sa.column('owner_kind', sa.String),
                         sa.column('owner_id', sa.Integer), sa.column('published', postgresql.JSONB),
                         sa.column('version', sa.Integer), sa.column('updated_at', sa.DateTime))
    version = sa.table('token_set_version', sa.column('token_set_id', sa.Integer), sa.column('version', sa.Integer),
                       sa.column('data', postgresql.JSONB), sa.column('published_at', sa.DateTime))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    themes = connection.execute(sa.text(
        "SELECT id, base_theme FROM custom_theme WHERE id NOT IN "
        "(SELECT owner_id FROM token_set WHERE owner_kind = 'theme') ORDER BY id")).fetchall()
    for theme_id, base_theme in themes:
        data = base_data(base_theme)
        set_id = connection.execute(token_set.insert().values(owner_kind='theme', owner_id=theme_id, published=data,
                                                              version=1, updated_at=now)
                                    .returning(token_set.c.id)).scalar_one()
        connection.execute(version.insert().values(token_set_id=set_id, version=1, data=data, published_at=now))


def downgrade():
    # every theme's look goes, seeded or edited since; uploads' rows go, their stored files stay as orphans
    op.execute("DELETE FROM token_set_version WHERE token_set_id IN "
               "(SELECT id FROM token_set WHERE owner_kind = 'theme')")
    op.execute("DELETE FROM token_set WHERE owner_kind = 'theme'")
    op.execute("DELETE FROM token_asset WHERE owner_kind = 'theme'")
