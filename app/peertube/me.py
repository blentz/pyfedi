"""The signed-in person as PeerTube's apps read and change it (spec 2026-11-09-peertube-login-design §3): GET and PUT
users/me. Every field the official app requires is there; each setting PieFed has not got is PeerTube's default,
the welcome and setup prompts answered as already seen."""
import hashlib

from flask import g, jsonify, request
from sqlalchemy import and_, desc, or_

from app import db
from app.constants import COMMUNITY_KIND_VIDEO_CHANNEL
from app.models import Community, CommunityMember, User
from app.oauth_server import tokens
from app.peertube import bp, entities
from app.peertube.auth import problem, signed_in
from app.peertube.videos import UNLIMITED, listable_communities
from app.shared.media import can_upload_media
from app.user.profile_text import set_profile_text
import app.shared.account as shared_account

PASSWORD_REFUSALS = {'incorrect_login': 'The current password is not right',
                     'invalid_password': 'The new password must be 8 to 129 characters long',
                     'incorrect_totp_token': 'That code is not right',
                     'missing_totp_secret': 'No two-factor request is waiting',
                     'totp_already_enabled': 'Two-factor authentication is already on'}

MAX_DISPLAY_NAME, MAX_DESCRIPTION = 120, 5000
NSFW_POLICIES = {0: 'display', 1: 'do_not_list'}   # PieFed's hide_nsfw; its blur and fade are PeerTube's blur
# PeerTube's notification settings, each 1 (shown in the app, no email): PieFed's own settings stay on the web
NOTIFICATION_SETTINGS = ('newVideoFromSubscription', 'newCommentOnMyVideo', 'abuseAsModerator',
                         'videoAutoBlacklistAsModerator', 'blacklistOnMyVideo', 'myVideoPublished',
                         'myVideoImportFinished', 'newUserRegistration', 'newFollow', 'commentMention',
                         'newInstanceFollower', 'autoInstanceFollowing', 'abuseStateChange', 'abuseNewMessage',
                         'newPeerTubeVersion', 'newPluginVersion', 'myVideoStudioEditionFinished',
                         'myVideoTranscriptionGenerated')


def owned_channels(user: User) -> list[Community]:
    """The person's channels in PeerTube's terms: the communities they own, and the video communities they may upload
    to as a moderator (app.shared.media.can_upload_media, W2.3), so the app offers each one an upload goes to."""
    mine = db.session.query(Community).join(CommunityMember, CommunityMember.community_id == Community.id).filter(
        CommunityMember.user_id == user.id, CommunityMember.is_banned == False,
        or_(CommunityMember.is_owner == True,
            and_(CommunityMember.is_moderator == True, Community.kind == COMMUNITY_KIND_VIDEO_CHANNEL))) \
        .order_by(desc(Community.total_subscriptions_count), Community.id).limit(1000)
    return [community for community in listable_communities(mine)
            if community.is_owner(user) or can_upload_media(user, community)]


def _role(user: User) -> dict:
    return {'id': 0, 'label': 'Administrator'} if user.is_admin() else {'id': 2, 'label': 'User'}


def me(user: User, with_email: bool) -> dict:
    """`with_email` only for a token from this domain's PeerTube local client, which the person gave their password
    to: another app's token reads users/me too but was never trusted with the address (security review 2026-11-09)."""
    when = entities.timestamp(user.created or entities.EPOCH)
    return {
        'id': user.id, 'username': user.user_name, 'email': (user.email or '') if with_email else '',
        'emailVerified': True,
        'pendingEmail': None, 'createdAt': when, 'lastLoginDate': entities.timestamp(user.last_seen or user.created
                                                                                     or entities.EPOCH),
        'account': entities.account(user), 'role': _role(user), 'blocked': False, 'blockedReason': None,
        'nsfwPolicy': NSFW_POLICIES.get(user.hide_nsfw, 'blur'), 'p2pEnabled': False, 'videosHistoryEnabled': True,
        'autoPlayVideo': True, 'autoPlayNextVideo': True, 'autoPlayNextVideoPlaylist': True, 'videoLanguages': None,
        'theme': 'instance-default', 'noInstanceConfigWarningModal': True, 'noAccountSetupWarningModal': True,
        'noWelcomeModal': True, 'videoQuota': UNLIMITED, 'videoQuotaDaily': UNLIMITED,
        'videoChannels': [entities.channel(community) for community in owned_channels(user)],
        'notificationSettings': {name: 1 for name in NOTIFICATION_SETTINGS},
        'pluginAuth': None, 'twoFactorEnabled': bool(user.totp_secrets.count()),
    }


@bp.route('/api/v1/users/me')
@signed_in()
def get_me():
    return jsonify(me(g.oauth_user, g.oauth_token.app.client_id == tokens.local_client_id()))


def _text(fields: dict, name: str, limit: int) -> str | None:
    value = fields.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(name)
    return value.strip()


@bp.route('/api/v1/users/me', methods=['PUT'])
@signed_in('write')
def update_me():
    """The display name and description change; PeerTube's player and modal settings, which PieFed has not got, are
    taken and left as they are, as PeerTube leaves a field it does not know."""
    fields = _fields()
    try:
        display_name = _text(fields, 'displayName', MAX_DISPLAY_NAME)
        description = _text(fields, 'description', MAX_DESCRIPTION)
    except ValueError as invalid:
        return problem(400, 'invalid_request', f'{invalid} is too long or not text')
    if 'password' in fields:   # PeerTube's change-password form: the current password first (app.shared.account)
        if (refusal := local_client_only()) is not None:
            return refusal
        try:
            shared_account.change_password(g.oauth_user, fields.get('currentPassword'), fields.get('password'))
        except Exception as refused:
            return problem(400, 'invalid_request', PASSWORD_REFUSALS.get(str(refused), str(refused)))
    if display_name is not None or description is not None:
        set_profile_text(g.oauth_user, display_name, description)
    return '', 204


def local_client_only():
    """An account's security (its password, its second factor) is changed only through this instance's own local
    client, whose token the person got by giving it their password: never by another app's token, whatever its
    scope (security review 2026-11-30). A refusal, or None."""
    if g.oauth_token.app.client_id != tokens.local_client_id():
        return problem(403, 'forbidden', "An account's password and two-factor login are changed through this "
                                         "instance's own app or its web pages")
    return None


def _own(user_id: int):
    """Two-factor login is set up for oneself alone, through the local client."""
    if user_id != g.oauth_user.id:
        return problem(403, 'forbidden', 'You can only change your own account')
    return local_client_only()


def _request_token(secret: str) -> str:
    """What names a pending secret to its confirmation: a digest of it, sent to the one who was given the secret."""
    return hashlib.sha256(secret.encode()).hexdigest()[:32]


@bp.route('/api/v1/users/<int:user_id>/two-factor/request', methods=['POST'])
@signed_in('write')
def two_factor_request(user_id):
    """A new secret, after the current password (PeerTube's rule; app.shared.account keeps it until a code)."""
    refusal = _own(user_id)
    if refusal:
        return refusal
    fields = _fields()
    try:
        shared_account.check_current_password(g.oauth_user, fields.get('currentPassword'))
        secret, uri = shared_account.totp_begin(g.oauth_user)
    except Exception as refused:
        return problem(400, 'invalid_request', PASSWORD_REFUSALS.get(str(refused), str(refused)))
    return jsonify({'otpRequest': {'requestToken': _request_token(secret), 'secret': secret, 'uri': uri}})


@bp.route('/api/v1/users/<int:user_id>/two-factor/confirm-request', methods=['POST'])
@signed_in('write')
def two_factor_confirm(user_id):
    """Two-factor login on, by a code from the secret just requested, which `requestToken` names."""
    refusal = _own(user_id)
    if refusal:
        return refusal
    fields = _fields()
    pending = shared_account.totp_pending(g.oauth_user)
    if pending is None or fields.get('requestToken') != _request_token(pending):
        return problem(400, 'invalid_request', 'No two-factor request of that token is waiting')
    try:
        shared_account.totp_enable(g.oauth_user, fields.get('otpToken'))
    except Exception as refused:
        return problem(400, 'invalid_request', PASSWORD_REFUSALS.get(str(refused), str(refused)))
    return '', 204


@bp.route('/api/v1/users/<int:user_id>/two-factor/disable', methods=['POST'])
@signed_in('write')
def two_factor_disable(user_id):
    """Two-factor login off, after the current password (PeerTube's rule) and a code from the person's own secret
    (`otpToken`, which PeerTube's form does not send: stricter, so a stolen password alone cannot take it away)."""
    refusal = _own(user_id)
    if refusal:
        return refusal
    try:
        fields = _fields()
        shared_account.totp_disable(g.oauth_user, fields.get('currentPassword'), fields.get('otpToken'))
    except Exception as refused:
        return problem(400, 'invalid_request', PASSWORD_REFUSALS.get(str(refused), str(refused)))
    return '', 204


def _fields() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else request.form.to_dict()


@bp.route('/api/v1/users/me/video-quota-used')
@signed_in()
def video_quota_used():
    """PieFed meters no uploads (the quota is UNLIMITED), so nothing of it is used."""
    return jsonify({'videoQuotaUsed': 0, 'videoQuotaUsedDaily': 0})
