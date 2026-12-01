"""Profile customization's routes (modern UI plan P4), on the `ui` blueprint: pinning posts, and reordering pins.

Every change is the signed-in person's own profile, checked again here (the templates only hide what one cannot do),
and federates the profile again (an Update of the Person carries its `featured` collection)."""
from __future__ import annotations

from flask import abort, flash, redirect, url_for
from flask_babel import _
from flask_login import current_user
from sqlalchemy import func

from app import db
from app.models import Post, ProfilePin
from app.profiles import PINS_MAX, federate_profile, move, pinnable, pins_of
from app.ui_actions import fragment_or_back, to_post
from app.ui_routes import bp
from app.utils import approval_required, login_required, render_template, validation_required

_PG_INT_MAX = 2 ** 31 - 1


def _post(post_id: int) -> Post:
    post = db.session.get(Post, post_id) if 0 < post_id <= _PG_INT_MAX else None
    if post is None:
        abort(404)
    return post


@bp.route('/post/<int:post_id>/pin', methods=['POST'])
@fragment_or_back(to_post)
@login_required
@validation_required
@approval_required
def pin_post(post_id: int):
    post = _post(post_id)
    if not pinnable(post, current_user):
        abort(403)
    pins = pins_of(current_user)
    if any(pin.post_id == post.id for pin in pins):
        return render_template('user/_pin_state.html', post=post, pinned=True)
    if len(pins) >= PINS_MAX:
        abort(409, description=_('You can pin %(num)d posts at most. Unpin one first.', num=PINS_MAX))
    next_position = (db.session.query(func.max(ProfilePin.position)).filter_by(user_id=current_user.id).scalar() or 0) + 1
    db.session.add(ProfilePin(user_id=current_user.id, post_id=post.id, position=next_position if pins else 0))
    db.session.commit()
    federate_profile(current_user)
    return render_template('user/_pin_state.html', post=post, pinned=True)


@bp.route('/post/<int:post_id>/unpin', methods=['POST'])
@fragment_or_back(to_post)
@login_required
def unpin_post(post_id: int):
    post = _post(post_id)
    pin = ProfilePin.query.filter_by(user_id=current_user.id, post_id=post.id).first()
    if pin is not None:
        db.session.delete(pin)
        db.session.commit()
        federate_profile(current_user)
    return render_template('user/_pin_state.html', post=post, pinned=False)


@bp.route('/user/pins/<int:pin_id>/<direction>', methods=['POST'])
@login_required
def move_pin(pin_id: int, direction: str):
    if direction not in ('up', 'down'):
        abort(404)
    pins = pins_of(current_user)
    if move(pins, pin_id, -1 if direction == 'up' else 1):
        db.session.commit()
        federate_profile(current_user)
    else:
        flash(_('That pin cannot move that way.'))
    return redirect(url_for('user.edit_profile', actor=current_user.link()) + '#pins')
