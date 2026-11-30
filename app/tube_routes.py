"""Tube mode's pages (modern UI plan P3 task 3), on the `ui` blueprint: the grid's kiosks.

Modern pages only: a classic viewer is sent to the home page's Videos & Podcasts filter, the closest classic page."""
from __future__ import annotations

from flask import abort, redirect, request, url_for
from flask_babel import lazy_gettext as _l
from flask_login import current_user

from app import ui
from app.reads import tube
from app.ui_routes import bp
from app.utils import recently_upvoted_posts, render_template, user_filters_home

TITLES = {'trending': _l('Trending'), 'recent': _l('Recent'), 'subscriptions': _l('Subscriptions'), 'local': _l('This server')}


@bp.route('/tube', methods=['GET'])
@bp.route('/tube/<kiosk>', methods=['GET'])
def tube_grid(kiosk: str = 'trending'):
    if kiosk not in tube.KIOSKS:
        abort(404)
    if ui.current_ui() != ui.MODERN:
        return redirect('/home/new/media')
    viewer = current_user if current_user.is_authenticated else None
    if kiosk == 'subscriptions' and viewer is None:
        return redirect(url_for('ui.tube_grid', kiosk='recent'))
    page = request.args.get('page', 1, type=int)
    page = page if 0 < page <= 1000 else 1   # the browser's number: bounded
    posts = tube.kiosk(viewer, kiosk, page)
    return render_template('tube/grid.html', kiosk=kiosk, posts=posts, title=str(TITLES[kiosk]),
                           content_filters=user_filters_home(viewer.id) if viewer else {},
                           recently_upvoted=sorted(recently_upvoted_posts(viewer.id)) if viewer else [],
                           prev_url=url_for('ui.tube_grid', kiosk=kiosk, page=posts.prev_num) if posts.has_prev else None,
                           next_url=url_for('ui.tube_grid', kiosk=kiosk, page=posts.next_num) if posts.has_next else None)
