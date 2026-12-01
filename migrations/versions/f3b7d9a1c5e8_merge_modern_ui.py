"""merge the modern UI migrations with the deployment branch's

Revision ID: f3b7d9a1c5e8
Revises: e7c3a9d1f5b8, d5f7b9c1e3a6
Create Date: 2026-12-01 16:00:00.000000

Merging the modern UI left two heads, both from c4a9e2f7b6d1: the modern UI's chain (the default UI, the per-person
UI, token sets and their uploads, profile customization, pins and featured items, community theming, the merged
view theme, media captions) ending at d5f7b9c1e3a6, and this branch's (thread mutes, followed and featured tags,
endorsements, account states and warnings, report assignment and soft delete, sign-up blocks, site-hidden posts,
watched word lists) ending at e7c3a9d1f5b8. The two create no table in common and add different columns to `user`.
A database already at e7c3a9d1f5b8 runs the modern UI's ten migrations and then this one; a new database runs both
chains.
"""

revision = 'f3b7d9a1c5e8'
down_revision = ('e7c3a9d1f5b8', 'd5f7b9c1e3a6')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
