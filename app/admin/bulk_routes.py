"""Bulk actions in the admin queues and lists (usability D19).

A wave of N spam sign-ups took N clicks, each with its own page load. The registration queue, the report queue and
the users list now have a checkbox per row and an action for the rows ticked. The first POST shows one confirmation
naming how many rows and which; the second, with `confirmed`, acts. Each row goes through the same function and the
same permission test as its own button, so a row `current_user` may not act on, or one no longer waiting, is skipped
and counted rather than failing the rest.
"""
from __future__ import annotations

from typing import Callable

from flask import abort, flash, redirect, request, url_for
from werkzeug.exceptions import NotFound
from flask_babel import _, ngettext
from flask_login import current_user

from app import db
from app.admin import bp
from app.admin.routes import (REPORT_STATUS_FILTERS, _open_report_in_scope, approve_registration, delete_user_account,
                              deny_registration)
from app.admin.scope import scope_for
from app.models import Report, User, UserRegistration
from app.permissions import may_act_on_user, user_access
from app.shared.report import ignore_report, resolve_report
from app.utils import login_required, permission_held_anywhere, render_template

MAX_ROWS = 500       # more than any page lists; a longer list is refused rather than cut short
SHOWN_NAMES = 50     # the confirmation names this many, then says how many more


def selected_ids() -> list[int]:
    """The ids ticked, in order, each once."""
    ids = []
    for value in request.form.getlist('ids'):
        if value.isascii() and value.isdigit() and int(value) not in ids:
            ids.append(int(value))
    if len(ids) > MAX_ROWS:
        abort(400)
    return ids


def _confirm_or_run(ids: list[int], names: list[str], action: str, question: str, button: str,
                    run: Callable[[int], bool], done: Callable[[int], str], back: str, destructive: bool):
    if not ids:
        flash(_('Nothing was selected.'), 'warning')
        return redirect(back)
    if request.form.get('confirmed') != '1':
        return render_template('admin/bulk_confirm.html', title=question, question=question, ids=ids,
                               names=names[:SHOWN_NAMES], more=max(0, len(names) - SHOWN_NAMES), action=action,
                               back=back, destructive=destructive, form_action=request.path, button=button)
    acted = sum(1 for row_id in ids if run(row_id))
    message = done(acted)
    skipped = len(ids) - acted
    if skipped:
        message += ' ' + ngettext('%(num)d was skipped: it was no longer waiting, or is not yours to act on.',
                                  '%(num)d were skipped: they were no longer waiting, or are not yours to act on.',
                                  skipped)
    flash(message, 'warning' if skipped else 'success')
    return redirect(back)


# ---------------------------------------------------------------------------------------------------------------------
# Registrations

@bp.route('/approve_registrations/bulk', methods=['POST'])
@login_required
@permission_held_anywhere('approve registrations')
def admin_approve_registrations_bulk():
    action = request.form.get('action')
    if action not in ('approve', 'deny'):
        abort(400)
    ids = selected_ids()

    def eligible(user):
        return user is not None and user_access('approve registrations', current_user.get_id(), on=user)

    def run(user_id):
        user = db.session.get(User, user_id)
        if not eligible(user):
            return False
        return approve_registration(user) if action == 'approve' else deny_registration(user)

    # only applications still waiting that the actor may decide: no one else's name is shown
    waiting = User.query.join(UserRegistration, UserRegistration.user_id == User.id).filter(
        User.id.in_(ids), UserRegistration.status == 0).all() if ids else []
    users = {user.id: user for user in waiting if eligible(user)}
    names = [users[user_id].user_name for user_id in ids if user_id in users]
    if action == 'approve':
        question = ngettext('Approve %(num)d application?', 'Approve %(num)d applications?', len(ids))
        done = lambda n: ngettext('%(num)d application approved.', '%(num)d applications approved.', n)   # noqa: E731
    else:
        question = ngettext('Deny %(num)d application and delete the account?',
                            'Deny %(num)d applications and delete the accounts?', len(ids))
        done = lambda n: ngettext('%(num)d application denied.', '%(num)d applications denied.', n)   # noqa: E731
    button = ngettext('Approve %(num)d', 'Approve %(num)d', len(ids)) if action == 'approve' else \
        ngettext('Deny and delete %(num)d', 'Deny and delete %(num)d', len(ids))
    return _confirm_or_run(ids, names, action, question, button, run, done,
                           url_for('admin.admin_approve_registrations'), destructive=action == 'deny')


# ---------------------------------------------------------------------------------------------------------------------
# Reports

@bp.route('/reports/bulk', methods=['POST'])
@login_required
@permission_held_anywhere('administer all users')
def admin_reports_bulk():
    action = request.form.get('action')
    if action not in ('resolve', 'ignore'):
        abort(400)
    ids = selected_ids()
    scope = scope_for('administer all users')
    reports = Report.query.filter(Report.id.in_(ids), Report.status.in_(REPORT_STATUS_FILTERS['open']),
                                  scope.report_clause()).all() if ids else []
    reasons = {report.id: report.reasons or _('(no reason given)') for report in reports}

    def run(report_id):
        try:
            report = _open_report_in_scope(report_id, scope)
        except NotFound:   # a report another admin has closed, or one outside the scope
            return False
        if action == 'resolve':
            resolve_report(report, also_resolve_others=False, actor=current_user)
        else:
            ignore_report(report, current_user)
        return True

    names = [f'#{report_id}: {reasons[report_id]}' for report_id in ids if report_id in reasons]
    if action == 'resolve':
        question = ngettext('Resolve %(num)d report?', 'Resolve %(num)d reports?', len(ids))
        done = lambda n: ngettext('%(num)d report resolved.', '%(num)d reports resolved.', n)   # noqa: E731
    else:
        question = ngettext('Ignore %(num)d report? New reports about the same things will be ignored too.',
                            'Ignore %(num)d reports? New reports about the same things will be ignored too.',
                            len(ids))
        done = lambda n: ngettext('%(num)d report ignored.', '%(num)d reports ignored.', n)   # noqa: E731
    button = ngettext('Resolve %(num)d', 'Resolve %(num)d', len(ids)) if action == 'resolve' else \
        ngettext('Ignore %(num)d', 'Ignore %(num)d', len(ids))
    return _confirm_or_run(ids, names, action, question, button, run, done, _back('admin.admin_reports'),
                           destructive=action == 'ignore')


# ---------------------------------------------------------------------------------------------------------------------
# Users

@bp.route('/users/bulk', methods=['POST'])
@login_required
@permission_held_anywhere('administer all users')
def admin_users_bulk():
    if request.form.get('action') != 'delete':
        abort(400)
    ids = selected_ids()

    def eligible(user):
        return user is not None and user.id != 1 and not user.deleted and \
            may_act_on_user(current_user, user, 'administer all users')

    def run(user_id):
        user = db.session.get(User, user_id)
        if not eligible(user):
            return False
        delete_user_account(user)
        return True

    # only accounts the actor may delete: no one else's name is shown
    users = {user.id: user for user in User.query.filter(User.id.in_(ids)) if eligible(user)} if ids else {}
    names = [users[user_id].link() for user_id in ids if user_id in users]
    question = ngettext('Delete %(num)d account?', 'Delete %(num)d accounts?', len(ids))
    done = lambda n: ngettext('%(num)d account hidden and being deleted in the background.',   # noqa: E731
                              '%(num)d accounts hidden and being deleted in the background.', n)
    button = ngettext('Delete %(num)d account', 'Delete %(num)d accounts', len(ids))
    return _confirm_or_run(ids, names, 'delete', question, button, run, done, _back('admin.admin_users'),
                           destructive=True)


def _back(endpoint: str) -> str:
    """The list page to return to, with the filters it was showing: `back` when it is that page, else the page."""
    page = url_for(endpoint)
    back = request.form.get('back', '')
    return back if back == page or back.startswith(page + '?') else page
