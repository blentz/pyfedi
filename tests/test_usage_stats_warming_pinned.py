"""keep_window_warm runs at most every WARM_EVERY_SECONDS per process (a module-level clock), on any request that
records a visit. Unpinned, it fired in whichever test happened to run once that much time had passed in its worker,
and a test whose Redis double had no `touch` failed then and only then: test_visibility_notification_titles'
reply-reminder form, on one CI run of two with the same code. Suite-wide it counts as just run (tests/conftest.py);
tests/test_usage_stats.py exercises it on purpose."""
from app import usage_stats


def test_the_window_counts_as_just_warmed_in_every_test():
    assert usage_stats._last_warmed is not None
    assert usage_stats.time.monotonic() - usage_stats._last_warmed < usage_stats.WARM_EVERY_SECONDS


def test_so_a_request_never_warms_it_in_a_test_that_is_not_about_it(app, monkeypatch):
    touched = []

    class Redis:
        def touch(self, *keys):
            touched.append(keys)

        def pipeline(self, transaction=False):
            raise AssertionError('keep_window_warm ran')

    usage_stats.keep_window_warm(Redis(), usage_stats.utcnow())
    assert touched == []
