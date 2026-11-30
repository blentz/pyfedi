"""The world the browser checks see (plan P0 task 9): run once inside test-runner, after `flask db upgrade`, before
the app serves them. The people and posts are the mockups' invented ones; every domain is under example.*. Dates and
ages are the same on every run, so screenshots do not change from run to run.

    python -m tests.ui.seed
"""
from datetime import datetime, timedelta

from app import create_app, db
from app.clock import utcnow
from app.models import first_config
from tests.factories import make_community, make_instance, make_post, make_post_reply, make_site, make_user

FIXED = datetime(2026, 11, 30, 9, 12)   # dates pages show as dates
AGE = timedelta(days=3)                   # posts and replies: pages show their age, so it is the same on every run


def seed() -> None:
    site = make_site()
    site.name = 'Site name'
    instance = make_instance('test.piefed.local', software='piefed')
    founder = make_user(instance, 'founder', local=True)
    ana = make_user(instance, 'ana', local=True)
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
    config = first_config()
    config.default_ui, config.offer_modern_ui, config.private_instance = 'modern', True, False
    db.session.commit()
    print(f'seeded: community {community.id}, post {post.id}, user {ana.user_name}')


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        seed()
