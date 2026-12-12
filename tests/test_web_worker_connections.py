"""gunicorn's `--preload` (entrypoint.sh) builds the app in the master and then forks every worker from it, again each
time a worker retires after `max_requests`. Building the app checks the primary domain against the database
(app.storefront.check_primary_domain), and the connection that check opened stayed in the master's pool: every worker
inherited it, and the workers then shared one socket. Requests answered one another's queries: `lost synchronization
with server`, `insufficient data in "T" message`, `Could not locate column in row for column 'site.id'` and
`IndexError: tuple index out of range` from unrelated routes in several workers at once, for as long as the master's
socket stayed open. The Celery worker had the same fault (test_celery_worker_connections.py)."""
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

import app as app_pkg
from app import db


def test_building_the_app_leaves_no_database_connection_in_the_pool(app):
    from app import create_app
    from tests.conftest import TestConfig

    connects = []

    def count(connection):
        connects.append(connection)

    event.listen(Engine, 'engine_connect', count)
    try:
        built = create_app(TestConfig)
    finally:
        event.remove(Engine, 'engine_connect', count)

    assert connects, 'building the app no longer touches the database: this test checks nothing'
    with built.app_context():
        assert (db.engine.pool.checkedin(), db.engine.pool.checkedout()) == (0, 0)
        db.engine.dispose()


def test_a_forked_process_discards_the_pooled_connections_it_inherited(app):
    """A worker gunicorn re-forks later comes from a master that may have connected again since it was built."""
    with app.app_context():
        db.session.execute(text('SELECT 1'))
        db.session.commit()
        assert db.engine.pool.checkedin() >= 1

        app_pkg._forget_inherited_connections()

        assert (db.engine.pool.checkedin(), db.engine.pool.checkedout()) == (0, 0)

