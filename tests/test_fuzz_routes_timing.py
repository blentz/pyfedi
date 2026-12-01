"""What the route oracle's budget times (FR1): the request alone. The snapshot restore that follows each input (a
bulk rewrite of every table the request touched, and a scan of Redis's keys) is the harness's own work; timed with the
request, it put a 30 ms read over its 4 s budget whenever the restore waited on a loaded database (a full parallel
run, the PeerTube account videos seed: 5.1 s)."""
import time
from pathlib import Path

from tests.fuzz import routes

SEED = Path(__file__).parent / 'fuzz' / 'corpus' / 'routes_peertube' / 'rule-921e21f0'   # GET .../accounts/<h>/videos
RESTORE_PAUSE_S = 2.0


def test_the_budget_times_the_request_not_the_restore(db_session, monkeypatch):
    routes.prepare(force=True)
    try:
        routes.check('peertube', SEED.read_bytes())   # warm: the first request of a process compiles and caches
        real = routes.restore

        def slow_restore():
            time.sleep(RESTORE_PAUSE_S)
            real()

        monkeypatch.setattr(routes, 'restore', slow_restore)
        _label, elapsed_ms = routes.check('peertube', SEED.read_bytes())
        assert elapsed_ms < RESTORE_PAUSE_S * 1000, elapsed_ms
    finally:
        monkeypatch.undo()
        routes.forget()


def _slow_view(app, monkeypatch, slow_calls):
    """The seed's view, slowed by RESTORE_PAUSE_S on its first `slow_calls` calls (all of them for None)."""
    endpoint = 'peertube.account_videos'
    real, calls = app.view_functions[endpoint], []

    def view(*args, **kwargs):
        calls.append(1)
        if slow_calls is None or len(calls) <= slow_calls:
            time.sleep(RESTORE_PAUSE_S)
        return real(*args, **kwargs)

    monkeypatch.setitem(app.view_functions, endpoint, view)
    return calls


def test_a_routes_first_request_in_a_process_is_its_warm_up_not_its_time(app, db_session, monkeypatch):
    """A route's first request in a process compiles its templates and queries and fills its caches (about 10 times
    its warm time here); under a loaded full run that cold start alone went over budget. The budget is a warm
    request's: a route new to the process is asked once untimed first."""
    monkeypatch.setattr(routes, '_WARM_RULES', set(), raising=False)
    routes.prepare(force=True)
    try:
        calls = _slow_view(app, monkeypatch, slow_calls=1)
        _label, elapsed_ms = routes.check('peertube', SEED.read_bytes())
        assert elapsed_ms < RESTORE_PAUSE_S * 1000 and len(calls) == 2
        _label, elapsed_ms = routes.check('peertube', SEED.read_bytes())
        assert len(calls) == 3   # warm now: asked once
    finally:
        monkeypatch.undo()
        routes.forget()


def test_a_route_slow_every_time_is_still_timed_slow(app, db_session, monkeypatch):
    monkeypatch.setattr(routes, '_WARM_RULES', set(), raising=False)
    routes.prepare(force=True)
    try:
        _slow_view(app, monkeypatch, slow_calls=None)
        _label, elapsed_ms = routes.check('peertube', SEED.read_bytes())
        assert elapsed_ms >= RESTORE_PAUSE_S * 1000
    finally:
        monkeypatch.undo()
        routes.forget()
