"""A moderator's and an admin's part of Lemmy's API (spec 2026-11-10-lemmy-v3-design §6, ruling L2). Jerboa asks two
counts on every start for a person who moderates or administers, and shows an error for one that fails, so they
answer zero. A moderator removes, restores, locks and features a post and removes a comment from Jerboa's menu, through
alpha's handlers (so app/shared's checks, modlog and federation); the report queue and bans stay on the web, not_found
here."""
from flask import jsonify, request

from app.api.alpha.schema import FeaturePostRequest, LockPostRequest, RemoveCommentRequest, RemovePostRequest
from app.api.alpha.utils.post import post_post_feature, post_post_lock, post_post_remove
from app.api.alpha.utils.reply import post_reply_remove
from app.lemmy import arguments, bp, shapes
from app.utils import authorise_api_user


@bp.route('/api/v3/user/report_count')   # where Lemmy 0.19 serves it
def report_count():
    authorise_api_user(request.headers.get('Authorization'))
    return jsonify(community_id=request.args.get('community_id', type=int), comment_reports=0, post_reports=0,
                   private_message_reports=0)


@bp.route('/api/v3/admin/registration_application/count')
def registration_application_count():
    authorise_api_user(request.headers.get('Authorization'))
    return jsonify(registration_applications=0)


def _post_response(alpha: dict):
    return jsonify(post_view=shapes.post_view(alpha['post_view']))


@bp.route('/api/v3/post/remove', methods=['POST'])
def remove_post():
    return _post_response(post_post_remove(arguments.auth(), arguments.body(RemovePostRequest)))


@bp.route('/api/v3/post/lock', methods=['POST'])
def lock_post():
    return _post_response(post_post_lock(arguments.auth(), arguments.body(LockPostRequest)))


@bp.route('/api/v3/post/feature', methods=['POST'])
def feature_post():
    return _post_response(post_post_feature(arguments.auth(), arguments.body(FeaturePostRequest)))


@bp.route('/api/v3/comment/remove', methods=['POST'])
def remove_comment():
    alpha = post_reply_remove(arguments.auth(), arguments.body(RemoveCommentRequest))
    return jsonify(comment_view=shapes.comment_view(alpha['comment_view']), recipient_ids=[])
