"""each federating hosted domain has its own microblogs community (spec 2026-12-09-per-domain-microblogs-design.md)

Revision ID: f7c3a9e5b1d4
Revises: b2d6f8a4c1e7
Create Date: 2026-12-09 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


revision = 'f7c3a9e5b1d4'
down_revision = 'b2d6f8a4c1e7'
branch_labels = None
depends_on = None

# Each sister's community is a copy of the primary domain's (its title, description, flags), with its own id, keys,
# URLs, domain and instance row, no members or counts. A copy, not a list of values: a column added later with only a
# Python-side default is copied, not left NULL. No primary row yet: nothing to copy, and find_microblogging_community
# makes each domain's on first use. A domain that has a local community of that name (its own microblogs community,
# or one of another kind: spec PM7) is skipped, so running this again changes nothing.
PRIMARY = """SELECT c.id FROM community c
             WHERE c.kind = 'microblogs' AND c.ap_id IS NULL
               AND (c.site_domain_id IS NULL OR c.site_domain_id = (SELECT id FROM site_domain WHERE is_primary))
             ORDER BY c.id LIMIT 1"""
SISTERS = """SELECT d.id, d.domain, d.scheme, d.instance_id,
                    EXISTS (SELECT 1 FROM community c WHERE c.site_domain_id = d.id AND c.ap_id IS NULL
                            AND lower(c.name) = 'microblogs') AS taken,
                    EXISTS (SELECT 1 FROM community c WHERE c.site_domain_id = d.id AND c.ap_id IS NULL
                            AND lower(c.name) = 'microblogs' AND c.kind != 'microblogs') AS clash
             FROM site_domain d WHERE NOT d.is_primary AND d.federates ORDER BY d.id"""
OWN = {'id', 'public_key', 'private_key', 'ap_profile_id', 'ap_public_url', 'ap_followers_url', 'ap_moderators_url',
       'ap_domain', 'site_domain_id', 'instance_id', 'subscriptions_count', 'total_subscriptions_count', 'post_count',
       'post_reply_count', 'active_daily', 'active_weekly', 'active_monthly', 'active_6monthly', 'created_at',
       'last_active', 'first_federated_at'}
# The ones this made and nothing has used: no post, no member
REMOVABLE = """DELETE FROM community c
               USING site_domain d
               WHERE c.site_domain_id = d.id AND NOT d.is_primary AND c.kind = 'microblogs' AND c.ap_id IS NULL
                 AND NOT EXISTS (SELECT 1 FROM post p WHERE p.community_id = c.id)
                 AND NOT EXISTS (SELECT 1 FROM community_member m WHERE m.community_id = c.id)"""


def _keypair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_key = key.private_bytes(encoding=serialization.Encoding.PEM, format=serialization.PrivateFormat.PKCS8,
                                    encryption_algorithm=serialization.NoEncryption()).decode('ascii')
    public_key = key.public_key().public_bytes(encoding=serialization.Encoding.PEM,
                                               format=serialization.PublicFormat.SubjectPublicKeyInfo).decode('ascii')
    return private_key, public_key


def make_communities(connection) -> list[str]:
    """Make each federating sister's microblogs community; the domains skipped for a clash (PM7), which are printed."""
    primary = connection.execute(sa.text(PRIMARY)).scalar()
    if primary is None:
        return []
    copied = [column['name'] for column in sa.inspect(connection).get_columns('community') if column['name'] not in OWN]
    names = ', '.join(f'"{name}"' for name in copied)
    insert = sa.text(f"""INSERT INTO community ({names}, public_key, private_key, ap_profile_id, ap_public_url,
                                                ap_followers_url, ap_moderators_url, ap_domain, site_domain_id,
                                                instance_id, subscriptions_count, total_subscriptions_count,
                                                post_count, post_reply_count, active_daily, active_weekly,
                                                active_monthly, active_6monthly, created_at, last_active,
                                                first_federated_at)
                         SELECT {names}, :public_key, :private_key, :url, :url, :url || '/followers',
                                :url || '/moderators', :authority, :domain_id, :instance_id, 0, 0, 0, 0, 0, 0, 0, 0,
                                now() at time zone 'utc', now() at time zone 'utc', now() at time zone 'utc'
                         FROM community WHERE id = :primary""")
    clashes = []
    for domain_id, domain, scheme, instance_id, taken, clash in connection.execute(sa.text(SISTERS)).all():
        if clash:
            clashes.append(domain)
            print(f'{domain} has a local community named microblogs that is not its microblogs community: rename it '
                  f'so the domain can have one; until then its microblogs go to the primary domain\'s')
        if taken:
            continue
        authority = f'[{domain}]' if ':' in domain else domain
        private_key, public_key = _keypair()
        connection.execute(insert, {'public_key': public_key, 'private_key': private_key, 'authority': authority,
                                    'url': f'{scheme}://{authority}/c/microblogs', 'domain_id': domain_id,
                                    'instance_id': instance_id, 'primary': primary})
    return clashes


def upgrade():
    make_communities(op.get_bind())


def downgrade():
    op.execute(REMOVABLE)
