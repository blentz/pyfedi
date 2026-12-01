"""The plain-form token editor's pages (modern UI spec §8, Q10; plan P5 task 3), on the `ui` blueprint: one view for
every kind of set.

- `/community/<id>/appearance/theme`: a local community's (its moderators, and admins who may moderate it; Q9);
- `/user/appearance/profile`: what visitors to the signed-in person's profile see (MU7);
- `/user/appearance/theme`: the signed-in person's own theme, over every page they view (§5.3 layer 4);
- `/admin/appearance/theme`: the current domain's (admins who may change the site's settings).

Who may edit is asked of `app.tokens.sets.may_edit` on every request, and anyone else gets the same 404 as for an
owner that does not exist. Every posted set is validated by the server whatever the form held.
"""
from __future__ import annotations

import re

from flask import abort, flash, redirect, request, url_for
from flask_babel import _
from flask_login import current_user

from app import db
from app.models import Community
import app.storefront as storefront
from app.tokens import default_tokens, find
from app.tokens.editor import (FIELD_LABELS, ROLE_LABELS, SCHEME_LABELS, colour_name, data_from, font_choices,
                               form_values, name, overlaid)
from app.tokens.schema import DIMENSIONS, FAMILIES, FLAGS, NUMBERS, ROLES, SCHEMES
from app.tokens.sets import (discard_draft, history, may_edit, publish, remove, rollback, row_of, save_draft)
from app.tokens.validate import parse
from app.ui_routes import bp
from app.utils import login_required, render_template

ACTIONS = ('save', 'publish', 'discard', 'remove', 'restore')
_ROLE = re.compile('|'.join(sorted((re.escape(role) for role in ROLES), key=len, reverse=True)))


def readable(failure: str) -> str:
    """A validation failure with role names as the form labels them: 'light: Quieter text on Page background ...'."""
    failure = failure.replace('color.', '')
    return _ROLE.sub(lambda match: str(ROLE_LABELS[match.group(0)]), failure)


def _beneath(kind: str):
    """What the layers under the set show: the defaults, and for any set but a domain's, the domain's set."""
    tokens = default_tokens()
    if kind != 'domain':
        row = find('domain', storefront.current_storefront().instance_id)
        if row is not None and row.published is not None:
            tokens = overlaid(tokens, parse(row.published)[0])
    return tokens


def _editor(kind: str, owner_id: int, heading: str, back: str):
    if not may_edit(kind, owner_id, current_user):
        abort(404)
    failures, posted = [], None
    if request.method == 'POST':
        action = request.form.get('action')
        if action not in ACTIONS:
            abort(400)
        if action in ('save', 'publish'):
            posted, failures = data_from(request.form)
            if not failures and action == 'save':
                failures = save_draft(kind, owner_id, posted)
            elif not failures:
                failures = publish(kind, owner_id, current_user, data=posted)
                if failures and not save_draft(kind, owner_id, posted):   # the work is kept as the draft
                    db.session.commit()
            message = _('Draft saved.') if action == 'save' else _('Published.')
        elif action == 'discard':
            discard_draft(kind, owner_id)
            message = _('Draft discarded.')
        elif action == 'remove':
            remove(kind, owner_id, current_user)
            message = _('The theme was removed.')
        else:
            try:
                version = int(request.form.get('version', ''))
            except ValueError:
                abort(400)
            failures = rollback(kind, owner_id, version, current_user)
            message = _('Version %(version)d was published again.', version=version)
        if not failures:
            db.session.commit()
            flash(message)
            return redirect(request.path)
    row = row_of(kind, owner_id)
    current = posted if posted is not None else (row.draft if row is not None and row.draft is not None
                                                 else row.published if row is not None else None)
    return render_template('ui/modern/tokens/editor.html', title=heading, heading=heading, back=back, row=row,
                           values=form_values(current, _beneath(kind)), failures=[readable(f) for f in failures],
                           kept=history(kind, owner_id), roles=ROLES, schemes=SCHEMES, role_labels=ROLE_LABELS,
                           scheme_labels=SCHEME_LABELS, colour_name=colour_name, field_name=name,
                           field_labels=FIELD_LABELS, families=FAMILIES, numbers=NUMBERS, dimensions=DIMENSIONS,
                           flags=FLAGS, fonts=font_choices())


@bp.route('/community/<int:community_id>/appearance/theme', methods=['GET', 'POST'])
@login_required
def community_theme(community_id: int):
    community = db.session.get(Community, community_id) if 0 < community_id < 2 ** 31 else None
    if community is None:
        abort(404)
    return _editor('community', community.id, _('Theme of %(name)s', name=community.display_name()),
                   f'/c/{community.link()}')


@bp.route('/user/appearance/profile', methods=['GET', 'POST'])
@login_required
def profile_theme():
    return _editor('profile', current_user.id, _('Your profile\'s theme'), f'/u/{current_user.link()}')


@bp.route('/user/appearance/theme', methods=['GET', 'POST'])
@login_required
def own_theme():
    return _editor('user', current_user.id, _('Your theme'), url_for('user.user_settings'))


@bp.route('/admin/appearance/theme', methods=['GET', 'POST'])
@login_required
def domain_theme():
    return _editor('domain', storefront.current_storefront().instance_id, _('This site\'s theme'), '/admin/')
