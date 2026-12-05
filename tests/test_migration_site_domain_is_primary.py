"""Migration e4b8c2d6a1f3: site_domain.is_default becomes is_primary, its one-row index with it, the rows keeping
their values both ways (spec 2026-12-05-default-domain-design.md, DD1)."""
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from app import db
from app.models import SiteDomain
from tests.schema_history import PrimaryRename, load_revision


def test_the_revision_chain():
    migration = load_revision('e4b8c2d6a1f3_site_domain_is_primary.py')
    assert (migration.revision, migration.down_revision) == ('e4b8c2d6a1f3', 'f3a7c1e9d5b2')


def _columns_and_indexes(connection):
    inspector = inspect(connection)
    return ({column['name'] for column in inspector.get_columns('site_domain')},
            {index['name'] for index in inspector.get_indexes('site_domain')})


def test_it_renames_the_column_and_its_index_and_back(app, db_session):
    db.session.add_all([SiteDomain(domain='primary.example', is_primary=True), SiteDomain(domain='sister.example')])
    db.session.commit()
    db.session.close()
    rename = PrimaryRename()
    with db.engine.connect() as connection:
        transaction = connection.begin()
        try:
            columns, indexes = _columns_and_indexes(connection)
            assert 'is_primary' in columns and 'is_default' not in columns
            assert 'ix_site_domain_one_primary' in indexes
            with Operations.context(MigrationContext.configure(connection)):
                rename.downgrade()
                columns, indexes = _columns_and_indexes(connection)
                assert 'is_default' in columns and 'is_primary' not in columns
                assert 'ix_site_domain_one_default' in indexes and 'ix_site_domain_one_primary' not in indexes
                before = dict(connection.execute(text('SELECT domain, is_default FROM site_domain')).all())
                rename.upgrade()
            after = dict(connection.execute(text('SELECT domain, is_primary FROM site_domain')).all())
            columns, indexes = _columns_and_indexes(connection)
        finally:
            transaction.rollback()
    assert before == after == {'primary.example': True, 'sister.example': False}
    assert 'is_primary' in columns and 'ix_site_domain_one_primary' in indexes
