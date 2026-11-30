"""The world the browser checks see (plan P0 task 9): run once inside test-runner, after `flask db upgrade`, before
the app serves them. The people and posts are the mockups' invented ones; every domain is under example.*. Dates and
ages are the same on every run, so screenshots do not change from run to run.

    python -m tests.ui.seed
"""
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy_searchable import sql_expressions

from app import create_app, db
from app.activitypub.util import find_microblogging_community
from app.clock import utcnow
from app.constants import NOTIF_COMMUNITY, NOTIF_POST
from app.models import Community, Notification, PostBoost, UserFollower, first_config
from tests.factories import make_community, make_instance, make_post, make_post_reply, make_site, make_user

FIXED = datetime(2026, 11, 30, 9, 12)   # dates pages show as dates
AGE = timedelta(days=3)                   # posts and replies: pages show their age, so it is the same on every run
UI_PASSWORD = 'ui-checks-only-not-a-secret'   # the browser checks' sign-in, in the disposable test database alone


def seed() -> None:
    # The full-text search functions production gets at create_all time (as tests/conftest.py installs them for pytest);
    # `flask db upgrade` alone leaves them out, and search answers 500 without them.
    db.session.execute(text(str(sql_expressions)))
    site = make_site()
    site.name = 'Site name'
    instance = make_instance('test.piefed.local', software='piefed')
    founder = make_user(instance, 'founder', local=True)
    ana = make_user(instance, 'ana', local=True, with_keys=True)
    ben = make_user(instance, 'ben', local=True)
    for user, name in ((founder, 'Site founder'), (ana, 'Ana Ruiz'), (ben, 'Ben Okafor')):
        user.title, user.verified, user.created = name, True, FIXED
    community = make_community('woodworking', host='test.piefed.local')
    community.ap_id, community.title = None, 'Woodworking'
    community.description = 'Hand tools, power tools and the things we make with them. Beginners very welcome.'
    community.created_at = FIXED
    post = make_post(community, ana, None, title='Finally finished the walnut side table')
    post.body = 'A few things I learned about drawbore pins, mostly the hard way.'
    post.body_html = '<p>' + post.body + '</p>'
    post.posted_at = post.created_at = utcnow() - AGE
    reply = make_post_reply(post, ben, body='Did you offset the holes by more than 2 mm? Mine split at 3.')
    reply.posted_at = reply.created_at = utcnow() - AGE
    reply.body_html = '<p>' + reply.body + '</p>'
    answer = make_post_reply(post, ana, body='About 1.5 mm. Any more and oak splits too.')
    answer.parent_id, answer.depth, answer.body_html = reply.id, 1, '<p>About 1.5 mm. Any more and oak splits too.</p>'
    answer.posted_at = answer.created_at = utcnow() - AGE
    post.reply_count = 2
    # The signed-in checks (plan P1 task 14) sign in as Ana through the login form, with a password used nowhere else.
    ana.set_password(UI_PASSWORD)
    ana.unread_notifications = 1
    db.session.add_all([
        Notification(title='Ben Okafor replied to your post', user_id=ana.id, author_id=ben.id, notif_type=NOTIF_POST,
                     targets={'gen': '0', 'post_id': post.id, 'post_title': post.title, 'author_user_name': 'ben',
                              'comment_body': reply.body}, created_at=FIXED),
        Notification(title='New post in Woodworking', user_id=ana.id, author_id=ben.id, notif_type=NOTIF_COMMUNITY,
                     targets={'gen': '0', 'post_id': post.id, 'community_name': 'woodworking'}, created_at=FIXED,
                     read=True),
    ])
    # The microblogs community, which the app would otherwise make on the first request after this, a moment later
    microblogs = find_microblogging_community()
    # Microblog mode (plan P2): Ana follows Ben; Ben's notes, one a self-thread, Ana's reply to one; Ben boosts Ana's
    # discussion. Ana saw the top of her timeline after all of it, so the caught-up divider is first on every visit.
    db.session.add(UserFollower(local_user_id=ana.id, remote_user_id=ben.id, is_accepted=True, is_inward=False))
    notes = []
    for author, words in ((ben, 'Is there a reading list for people starting out with hand tools? Books, not videos.'),
                         (ben, 'Sharpening first. Everything gets easier once your edges are good.'),
                         (ana, 'The shop is finally insulated. Warm hands, straight cuts.')):
        note = make_post(microblogs, author, None, title='', microblog=True)
        note.private = False
        note.body = words
        note.body_html = '<p>' + words + '</p>'
        note.title = words[:50]
        note.posted_at = note.created_at = utcnow() - AGE
        notes.append(note)
    db.session.flush()
    thread = make_post_reply(notes[1], ben, body='2/ A cheap diamond plate is enough to start.')
    thread.body_html = '<p>2/ A cheap diamond plate is enough to start.</p>'
    thread.posted_at = thread.created_at = utcnow() - AGE
    ana_reply = make_post_reply(notes[0], ana, body='Start with one book on sharpening and nothing else for a month.')
    ana_reply.body_html = '<p>Start with one book on sharpening and nothing else for a month.</p>'
    ana_reply.posted_at = ana_reply.created_at = utcnow() - AGE
    notes[0].reply_count = notes[1].reply_count = 1
    db.session.add(PostBoost(user_id=ben.id, post_id=post.id, created_at=utcnow() - AGE))
    ana.timeline_seen_at = utcnow()
    # Every community's ages: shown as "3 days ago", the same on every run
    for each in Community.query.all():
        each.last_active = each.created_at = utcnow() - AGE
    config = first_config()
    config.default_ui, config.offer_modern_ui, config.private_instance = 'modern', True, False
    db.session.commit()
    print(f'seeded: community {community.id}, post {post.id}, user {ana.user_name}')


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        seed()
