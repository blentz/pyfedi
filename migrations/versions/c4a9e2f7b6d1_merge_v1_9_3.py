"""merge the v1.9.3 migrations with the myfedi branch's

Revision ID: c4a9e2f7b6d1
Revises: e2c6a9d4b7f3, d1dce63596e0
Create Date: 2026-11-29 12:00:00.000000

Merging v1.9.3 left two heads: upstream's chain from 7c5a293ed40c (ban_votes, blocklists, TOTP 2FA, the vote
indexes, wider activity ids and language codes) ending at d1dce63596e0, and this branch's ending at e2c6a9d4b7f3.
The two touch no table, column or index in common, except post and post_reply's ap_create_id and ap_announce_id,
which this branch had widened to 255 already (d7f3a9c2e4b1): upstream's d1dce63596e0 sets the same type again. A
database already at e2c6a9d4b7f3 runs upstream's five migrations and then this one; a new database runs both chains.
"""

revision = 'c4a9e2f7b6d1'
down_revision = ('e2c6a9d4b7f3', 'd1dce63596e0')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
