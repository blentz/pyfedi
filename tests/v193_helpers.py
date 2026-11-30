"""Helpers shared by the tests/test_v193_*.py files."""
from flask import g, session
from flask_wtf.csrf import generate_csrf


def csrf(app, client):
    """`login_required` checks a POST's CSRF token itself, whatever WTF_CSRF_ENABLED says.

    The app fixture keeps one app context pushed, so `g.csrf_token` left by an earlier request in the test would
    make generate_csrf skip writing the session; it is dropped first."""
    with app.test_request_context():
        g.pop('csrf_token', None)
        token = generate_csrf()
        raw = session['csrf_token']
    with client.session_transaction() as sess:
        sess['csrf_token'] = raw
    return token


def logged_in(app, user):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['_user_id'] = str(user.id)
        sess['_fresh'] = True
    return client


def flashes(client):
    with client.session_transaction() as sess:
        return list(sess.get('_flashes', []))
