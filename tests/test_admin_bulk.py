"""Bulk actions in the registration queue, the report queue and the users list (usability D19).

Each list has a box per row and an action for the rows ticked. The first POST shows one confirmation with the count
and the names, and changes nothing; the second, with `confirmed=1`, acts on each row through the same function and
permission test as the row's own button. Rows no longer waiting, or not the actor's to act on, are skipped and
counted.
"""
import re

import pytest

from app import db
from app.constants import REPORT_STATE_DISCARDED, REPORT_STATE_ESCALATED, REPORT_STATE_NEW, REPORT_STATE_RESOLVED
from app.models import ModLog, Report, Site, User, UserRegistration
from tests.factories import make_user
from tests.test_admin_federation import csrf

pytestmark = pytest.mark.usefixtures('site')


@pytest.fixture
def admin(app, admin_client):
    client, local, _remote = admin_client
    db.session.get(Site, 1).registration_mode = 'RequireApplication'
    db.session.commit()
    client.token = csrf(app, client)
    return client, local


def _applicant(local, name, verified=False):
    user = make_user(local, name, local=True)
    user.verified = verified
    db.session.add(UserRegistration(user_id=user.id, answer='hello', status=0))
    db.session.commit()
    return user


def _post(client, path, ids, action, confirmed=False, **extra):
    data = {'action': action, 'ids': [str(row_id) for row_id in ids], 'csrf_token': client.token, **extra}
    if confirmed:
        data['confirmed'] = '1'
    return client.post(path, data=data)


def _flashes(client):
    with client.session_transaction() as session:
        return [message for _category, message in session.get('_flashes', [])]


# ---------------------------------------------------------------------------------------------------------------------
# Registrations

def test_the_queue_has_a_box_per_application_and_the_bar(admin):
    client, local = admin
    first, second = _applicant(local, 'first'), _applicant(local, 'second')
    html = client.get('/admin/approve_registrations').get_data(as_text=True)
    assert 'id="bulk-registrations"' in html and 'action="/admin/approve_registrations/bulk"' in html
    for user in (first, second):
        assert re.search(rf'<input type="checkbox"[^>]*name="ids" value="{user.id}" form="bulk-registrations" '
                         rf'aria-label="Select {user.user_name}">', html)
    assert 'data-bulk-all="bulk-registrations"' in html and 'js/admin_bulk.js' in html


def test_the_first_post_asks_once_with_the_count_and_changes_nothing(admin):
    client, local = admin
    users = [_applicant(local, f'spam{n}') for n in range(3)]

    response = _post(client, '/admin/approve_registrations/bulk', [user.id for user in users], 'deny')

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<h1 class="mt-3">Deny 3 applications and delete the accounts?</h1>' in html
    assert [f'<li>spam{n}</li>' in html for n in range(3)] == [True] * 3
    assert 'class="btn btn-danger">Deny and delete 3</button>' in html
    assert '<input type="hidden" name="confirmed" value="1">' in html
    assert 'href="/admin/approve_registrations" class="btn btn-outline-secondary">Cancel' in html
    assert UserRegistration.query.filter_by(status=0).count() == 3


def test_approving_several_approves_each_and_logs_each(admin):
    client, local = admin
    users = [_applicant(local, 'alpha', verified=True), _applicant(local, 'beta')]

    response = _post(client, '/admin/approve_registrations/bulk', [user.id for user in users], 'approve', True)

    assert response.status_code == 302 and response.headers['Location'].endswith('/admin/approve_registrations')
    assert UserRegistration.query.filter_by(status=1).count() == 2
    assert ModLog.query.filter_by(action='approve_registration').count() == 2
    assert _flashes(client) == ['2 applications approved.']


def test_the_confirmation_for_approving_one(admin):
    client, local = admin
    user = _applicant(local, 'solo')
    html = _post(client, '/admin/approve_registrations/bulk', [user.id], 'approve').get_data(as_text=True)
    assert '<h1 class="mt-3">Approve 1 application?</h1>' in html and 'btn btn-primary">Approve 1</button>' in html


def test_denying_several_removes_each_account(admin):
    client, local = admin
    ids = [_applicant(local, f'wave{n}').id for n in range(3)]

    _post(client, '/admin/approve_registrations/bulk', ids, 'deny', True)

    assert User.query.filter(User.id.in_(ids)).count() == 0
    assert ModLog.query.filter_by(action='deny_registration').count() == 3
    assert _flashes(client) == ['3 applications denied.']


def test_a_row_no_longer_waiting_is_skipped_and_counted(admin):
    client, local = admin
    waiting = _applicant(local, 'waiting')
    done = _applicant(local, 'done')
    UserRegistration.query.filter_by(user_id=done.id).one().status = 1
    db.session.commit()

    _post(client, '/admin/approve_registrations/bulk', [waiting.id, done.id, 999999], 'approve', True)

    assert _flashes(client) == ['1 application approved. 2 were skipped: they were no longer waiting, or are not '
                                'yours to act on.']


def test_a_row_the_actor_may_not_act_on_is_skipped(admin, monkeypatch):
    client, local = admin
    user = _applicant(local, 'elsewhere')
    monkeypatch.setattr('app.admin.bulk_routes.user_access', lambda *args, **kwargs: False)

    _post(client, '/admin/approve_registrations/bulk', [user.id], 'approve', True)

    assert UserRegistration.query.filter_by(user_id=user.id).one().status == 0
    assert _flashes(client) == ['0 applications approved. 1 was skipped: it was no longer waiting, or is not yours to '
                                'act on.']


def test_nothing_ticked_goes_back_with_a_message(admin):
    client, _local = admin
    response = _post(client, '/admin/approve_registrations/bulk', [], 'approve')
    assert response.status_code == 302 and _flashes(client) == ['Nothing was selected.']


@pytest.mark.parametrize('path', ['/admin/approve_registrations/bulk', '/admin/reports/bulk', '/admin/users/bulk'])
def test_an_unknown_action_is_refused(admin, path):
    assert _post(admin[0], path, [1], 'explode').status_code == 400


def test_too_many_rows_are_refused_and_junk_ids_ignored(admin):
    client, local = admin
    assert _post(client, '/admin/approve_registrations/bulk', range(1, 502), 'approve').status_code == 400
    user = _applicant(local, 'real')
    html = client.post('/admin/approve_registrations/bulk',
                       data={'action': 'approve', 'ids': ['x', '-3', '²', str(user.id), str(user.id)],
                             'csrf_token': client.token}).get_data(
        as_text=True)
    assert 'Approve 1 application?' in html
    assert html.count(f'name="ids" value="{user.id}"') == 1


def test_a_long_list_names_fifty_and_counts_the_rest(admin):
    client, local = admin
    ids = [_applicant(local, f'bulk{n:02}').id for n in range(53)]
    html = _post(client, '/admin/approve_registrations/bulk', ids, 'approve').get_data(as_text=True)
    assert len(re.findall(r'<li>bulk\d\d</li>', html)) == 50
    assert '<p>and 3 more.</p>' in html


# ---------------------------------------------------------------------------------------------------------------------
# Reports

def _report(status=REPORT_STATE_NEW, reasons='spam'):
    report = Report(reasons=reasons, description='', status=status, type=1, source_instance_id=1, reporter_id=1)
    db.session.add(report)
    db.session.commit()
    return report


def test_the_report_queue_has_boxes_for_open_reports_only(admin):
    client, _local = admin
    new, escalated = _report(), _report(REPORT_STATE_ESCALATED)
    html = client.get('/admin/reports').get_data(as_text=True)
    assert 'id="bulk-reports"' in html
    for report in (new, escalated):
        assert f'name="ids" value="{report.id}" form="bulk-reports"' in html
    resolved = _report(REPORT_STATE_RESOLVED)
    html = client.get('/admin/reports?status=resolved').get_data(as_text=True)
    assert 'id="bulk-reports"' not in html and f'value="{resolved.id}" form="bulk-reports"' not in html


def test_no_bar_on_an_empty_queue(admin):
    assert 'id="bulk-reports"' not in admin[0].get('/admin/reports').get_data(as_text=True)


def test_resolving_several_reports(admin):
    client, _local = admin
    reports = [_report(reasons='first reason'), _report(REPORT_STATE_ESCALATED)]
    closed = _report(REPORT_STATE_RESOLVED)

    html = _post(client, '/admin/reports/bulk', [report.id for report in reports] + [closed.id], 'resolve',
                 back='/admin/reports?sort=oldest').get_data(as_text=True)
    assert 'Resolve 3 reports?' in html and f'<li>#{reports[0].id}: first reason</li>' in html
    assert f'<li>#{closed.id}' not in html   # not open: not named
    assert 'value="/admin/reports?sort=oldest"' in html

    response = _post(client, '/admin/reports/bulk', [report.id for report in reports] + [closed.id], 'resolve', True,
                     back='/admin/reports?sort=oldest')

    assert response.headers['Location'].endswith('/admin/reports?sort=oldest')
    db.session.expire_all()
    assert [db.session.get(Report, report.id).status for report in reports] == [REPORT_STATE_RESOLVED] * 2
    assert _flashes(client) == ['2 reports resolved. 1 was skipped: it was no longer waiting, or is not yours to act '
                                'on.']


def test_ignoring_several_reports(admin):
    client, _local = admin
    reports = [_report(reasons=None), _report()]
    html = _post(client, '/admin/reports/bulk', [report.id for report in reports], 'ignore').get_data(as_text=True)
    assert 'Ignore 2 reports? New reports about the same things will be ignored too.' in html
    assert f'<li>#{reports[0].id}: (no reason given)</li>' in html and 'btn btn-danger">Ignore 2</button>' in html

    _post(client, '/admin/reports/bulk', [report.id for report in reports], 'ignore', True, back='https://evil.example/')

    db.session.expire_all()
    assert [db.session.get(Report, report.id).status for report in reports] == [REPORT_STATE_DISCARDED] * 2
    assert _flashes(client) == ['2 reports ignored.']


def test_a_resolve_confirmation_for_one(admin):
    client, _local = admin
    report = _report()
    html = _post(client, '/admin/reports/bulk', [report.id], 'resolve').get_data(as_text=True)
    assert 'Resolve 1 report?' in html and 'btn btn-primary">Resolve 1</button>' in html


def test_a_foreign_back_address_is_not_followed(admin):
    client, _local = admin
    response = _post(client, '/admin/reports/bulk', [_report().id], 'resolve', True, back='https://evil.example/')
    assert response.headers['Location'].endswith('/admin/reports')


# ---------------------------------------------------------------------------------------------------------------------
# Users

def test_the_users_list_has_boxes_but_not_for_the_founder(admin):
    client, local = admin
    someone = make_user(local, 'someone', local=True)
    html = client.get('/admin/users').get_data(as_text=True)
    assert 'id="bulk-users"' in html
    assert f'name="ids" value="{someone.id}" form="bulk-users"' in html
    assert 'name="ids" value="1" form="bulk-users"' not in html


def test_deleting_several_accounts(admin):
    client, local = admin
    users = [make_user(local, f'spammer{n}', local=True) for n in range(2)]
    gone = make_user(local, 'gone', local=True)
    gone.deleted = True
    db.session.commit()
    ids = [user.id for user in users]

    html = _post(client, '/admin/users/bulk', ids + [gone.id, 1], 'delete').get_data(as_text=True)
    assert 'Delete 4 accounts?' in html and 'btn btn-danger">Delete 4 accounts</button>' in html

    _post(client, '/admin/users/bulk', ids + [gone.id, 1], 'delete', True, back='/admin/users?local_remote=local')

    db.session.expire_all()
    assert all(db.session.get(User, user_id).banned for user_id in ids)
    assert not db.session.get(User, 1).banned
    assert _flashes(client) == ['2 accounts hidden and being deleted in the background. 2 were skipped: they were no '
                                'longer waiting, or are not yours to act on.']


def test_one_account_and_one_the_actor_may_not_delete(admin, monkeypatch):
    client, local = admin
    user = make_user(local, 'protected', local=True)
    html = _post(client, '/admin/users/bulk', [user.id], 'delete').get_data(as_text=True)
    assert 'Delete 1 account?' in html and 'Delete 1 account</button>' in html
    monkeypatch.setattr('app.admin.bulk_routes.may_act_on_user', lambda *args: False)
    _post(client, '/admin/users/bulk', [user.id], 'delete', True)
    db.session.expire_all()
    assert not db.session.get(User, user.id).banned


def test_the_single_buttons_still_work(admin):
    """The bodies moved into approve_registration, deny_registration and delete_user_account."""
    client, local = admin
    approved, denied = _applicant(local, 'one'), _applicant(local, 'two')
    deleted = make_user(local, 'three', local=True)
    denied_id = denied.id
    token = {'csrf_token': client.token}
    client.post(f'/admin/approve_registrations/{approved.id}/approve', data=token)
    client.post(f'/admin/approve_registrations/{denied_id}/deny', data=token)
    client.post(f'/admin/user/{deleted.id}/delete', data=token)
    client.post(f'/admin/approve_registrations/{approved.id}/approve', data=token)   # nothing waiting any more
    db.session.expire_all()
    assert UserRegistration.query.filter_by(user_id=approved.id).one().status == 1
    assert db.session.get(User, denied_id) is None
    assert db.session.get(User, deleted.id).banned


# ---------------------------------------------------------------------------------------------------------------------
# The confirmation names only rows the actor may act on: ids are the poster's to choose

def test_the_confirmation_names_no_application_the_actor_may_not_decide(admin, monkeypatch):
    client, local = admin
    hidden = _applicant(local, 'outofscope')
    approved = _applicant(local, 'alreadyin')
    UserRegistration.query.filter_by(user_id=approved.id).one().status = 1
    stranger = make_user(local, 'noapplication', local=True)
    html = _post(client, '/admin/approve_registrations/bulk', [approved.id, stranger.id], 'approve').get_data(
        as_text=True)
    assert 'alreadyin' not in html and 'noapplication' not in html
    monkeypatch.setattr('app.admin.bulk_routes.user_access', lambda *args, **kwargs: False)
    assert 'outofscope' not in _post(client, '/admin/approve_registrations/bulk', [hidden.id], 'approve').get_data(
        as_text=True)


def test_the_confirmation_names_no_account_the_actor_may_not_delete(admin, monkeypatch):
    client, local = admin
    gone = make_user(local, 'alreadygone', local=True)
    gone.deleted = True
    db.session.commit()
    html = _post(client, '/admin/users/bulk', [1, gone.id], 'delete').get_data(as_text=True)
    assert 'alreadygone' not in html and '<li>theadmin</li>' not in html
    other = make_user(local, 'notmine', local=True)
    monkeypatch.setattr('app.admin.bulk_routes.may_act_on_user', lambda *args: False)
    assert '<li>notmine</li>' not in _post(client, '/admin/users/bulk', [other.id], 'delete').get_data(as_text=True)
