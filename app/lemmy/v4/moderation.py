"""A moderator's and an admin's part of Lemmy 1.0's API (spec 2026-11-30-lemmy-v4-design §3): the reports, removing,
locking and featuring, the vote lists, bans and the modlog, each over v3's code and alpha's handlers with their
permission checks."""
from flask import g

from app.lemmy import shapes as v3_shapes
from app.lemmy.v4 import shapes


def private_message_report_view(alpha: dict) -> dict:
    """PrivateMessageReportView, from alpha's (views.private_message_view variant 3) as v3 makes it: the reporter is
    `creator`, a neutral person when hidden here."""
    lemmy = v3_shapes.private_message_report_view(alpha)
    report = lemmy['private_message_report']
    creator = alpha['creator']
    return {'private_message_report': {'id': report['id'], 'creator_id': report['creator_id'],
                                       'private_message_id': report['private_message_id'],
                                       'original_pm_text': report['original_pm_text'], 'reason': report['reason'],
                                       'resolved': report['resolved'], 'published_at': report['published']},
            'private_message': shapes.private_message(alpha['private_message']),
            'creator': shapes.person(creator), 'private_message_creator': shapes.person(alpha['private_message_creator']),
            'creator_is_admin': creator['id'] in g.admin_ids, 'creator_banned': bool(creator['banned'])}
