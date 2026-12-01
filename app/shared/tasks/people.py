"""A local person's profile change, federated (modern UI plan P4 task 2; spec §6, MU19).

Until P4 nothing was sent when a person edited their profile: other servers saw it only when they next fetched the
actor. Now an `Update` of the Person (app.activitypub.person) goes to the instances of their accepted followers, which
is where Mastodon sends one, and which carries the fields and the `featured` collection of pinned posts."""
from flask import current_app

from app import celery
from app.activitypub.person import person_document
from app.activitypub.signature import default_context, send_post_request
from app.federation_urls import activity_id
from app.local_only import refused_outbound
from app.models import User
from app.utils import ap_datetime, get_task_session, patch_db_session, utcnow
from app.visibility import follower_instances

PUBLIC = 'https://www.w3.org/ns/activitystreams#Public'


def person_update(user: User) -> dict:
    document = person_document(user)
    document.pop('@context', None)
    document['updated'] = ap_datetime(utcnow())
    return {'@context': default_context(), 'id': activity_id('update', user), 'type': 'Update',
            'actor': user.public_url(), 'object': document, 'to': [PUBLIC], 'cc': [user.followers_url()]}


@celery.task
def update_person(send_async, user_id):
    with current_app.app_context():
        session = get_task_session()
        try:
            with patch_db_session(session):
                user = session.get(User, user_id)
                if user is None or not user.is_local() or user.deleted or user.banned or not user.private_key:
                    return
                update = person_update(user)
                for instance in follower_instances(user):
                    if instance.inbox and instance.online() and not refused_outbound(update, instance.inbox, session):
                        send_post_request(instance.inbox, update, user.private_key, f'{user.public_url()}#main-key')
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
