"""Which UI a page renders in: the classic UI or the modern one (modern UI spec §3.1, §11; plan P0 task 2).

Asked once per request, only by `app.utils.render_template`, so federation, the APIs, feeds and every other response
that is not an HTML page never change. In order:

1. The browser's override, the `ui` cookie `POST /ui/switch` sets ("Switch to classic", "Try the modern interface"). A
   cookie of its own, not the session: visitors never get a session cookie here. It lasts the browser session.
2. A signed-in member's own choice, `User.ui` ('' is "the domain's default").
3. The domain's `default_ui`.
4. Classic.

`modern` is honoured at steps 1 and 2 only while the domain offers it (`modern_offered`). Anything else in the
cookie or on the user, a value that is not one of the two names, is passed over, never trusted.
"""
from __future__ import annotations

import os
import re

import flask
import markupsafe
from flask import has_request_context, request
from flask_babel import lazy_gettext as _l
from flask_login import current_user

from app import storefront
import app.custom_themes as custom_themes
import app.tokens as tokens
import app.utils as utils   # app.utils imports this module: its names are looked up when called
from app.constants import COMMUNITY_KIND_MICROBLOGS, MICROBLOGS_COMMUNITY_NAME
from app.domain_config import effective

CLASSIC, MODERN = 'classic', 'modern'
UIS = (CLASSIC, MODERN)
COOKIE = 'ui'
PAGE_HEADER = 'X-PF-UI'   # sent by htmx from modern pages: which UI the asking page is in


def domain_default(domain) -> str:
    """The UI `domain` shows visitors and members who have not chosen: its `default_ui`, classic if unset or unknown."""
    value = effective(domain).get('default_ui')
    return value if value in UIS else CLASSIC


def modern_offered(domain=None) -> bool:
    """Whether members on `domain` (the request's, by default) may choose the modern UI: the domain offers it, or
    shows it by default, or the viewer manages the domain and is trying it before it is offered (§11)."""
    domain = domain or storefront.current_storefront()
    if effective(domain).get('offer_modern_ui') or domain_default(domain) == MODERN:
        return True
    if not current_user.is_authenticated:
        return False
    return custom_themes.manages_themes(current_user.id, domain)


def _allowed(value, domain) -> bool:
    return value == CLASSIC or (value == MODERN and modern_offered(domain))


def resolve() -> str:
    """The UI for this request, worked out afresh (`current_ui` memoises it)."""
    domain = storefront.current_storefront()
    override = flask.request.cookies.get(COOKIE)
    if _allowed(override, domain):
        return override
    if current_user.is_authenticated and _allowed(current_user.ui, domain):
        return current_user.ui
    return domain_default(domain)


_MEMO = 'pyfedi.ui'   # in the request's environ: one answer per request (g can outlive a request, as in tests)


def current_ui() -> str:
    """The UI this request's page renders in. Outside a request, classic."""
    if not has_request_context():
        return CLASSIC
    environ = flask.request.environ
    if _MEMO not in environ:
        environ[_MEMO] = resolve()
    return environ[_MEMO]


def is_modern() -> bool:
    return current_ui() == MODERN


def ui_choices() -> list[tuple[str, str]]:
    """The user settings select: the domain's default, classic, modern."""
    return [('', _l("This site's default")), (CLASSIC, _l('Classic')), (MODERN, _l('Modern'))]


def set_choice(value: str, response) -> bool:
    """Record `value` as this browser's UI (the `ui` cookie, on `response`) and, for a signed-in member, as their own
    choice. False, and nothing recorded, for a value that is not allowed here."""
    if not _allowed(value, storefront.current_storefront()):
        return False
    response.set_cookie(COOKIE, value, httponly=True, samesite='Lax')
    if current_user.is_authenticated:
        current_user.ui = value
    return True


def forget_choice(response) -> None:
    """Drop the browser's override, so the member's saved setting decides from the next page on."""
    if has_request_context() and COOKIE in flask.request.cookies:
        response.delete_cookie(COOKIE)


# --- Rendering (§3.2, MU11, MU20)

MODERN_DIR = 'ui/modern/'
SHELL = MODERN_DIR + 'compat_base.html'
_TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), 'templates')
_RENDERING = 'pyfedi.ui.rendering'
# The classic bases a classic page extends: the app's, and a shipped theme's (`themes/<theme>/base.html`)
_CLASSIC_BASE = re.compile(r'(?:themes/[^/]+/)?base\.html')


def has_modern(template_name: str) -> bool:
    return os.path.isfile(os.path.join(_TEMPLATE_ROOT, MODERN_DIR, template_name))


def render_modern(template_name: str, context: dict) -> str:
    """Page `template_name` in the modern UI: `ui/modern/<name>` where it has been ported, otherwise the classic
    template, whose base `compat_shell_for` swaps for the shell. Classic theme overrides and theme code never apply
    (MU11). Only pages rendered through here get the shell: a classic template rendered any other way (an email, an
    error page before the request was set up) keeps its own base."""
    environ = flask.request.environ
    environ[_RENDERING] = environ.get(_RENDERING, 0) + 1
    try:
        if has_modern(template_name) and page_is_modern():
            return flask.render_template(MODERN_DIR + template_name, **context)
        return flask.render_template(template_name, **context)
    finally:
        environ[_RENDERING] -= 1


def page_is_modern() -> bool:
    """Whether the page this response is for is a modern one (plan P1 task 1), so `ui/modern/<name>` may answer it.

    - A request that says so with `PAGE_HEADER` is: modern templates send it on every htmx request, and modern scripts
      on their own fetches.
    - Any other request a script made is not: htmx (`HX-Request`), or a fetch the browser marks with a `Sec-Fetch-Dest`
      other than a document. That is a classic page in the compatibility shell asking, and it gets the classic fragment
      it can show, never modern markup.
    - Anything else is a page being loaded, which is modern.

    The header picks a template and nothing else: whoever sends it may see only what the route already lets them see."""
    headers = flask.request.headers
    if headers.get(PAGE_HEADER) == MODERN:
        return True
    if headers.get('HX-Request'):
        return False
    return headers.get('Sec-Fetch-Dest', 'document') in ('document', 'iframe')


PAGE_HEADERS = (PAGE_HEADER, 'HX-Request', 'Sec-Fetch-Dest')   # what page_is_modern reads


def vary_on_page(response):
    """An after_request hook: an HTML answer rendered under the modern UI depends on every header `page_is_modern`
    reads, so caches must key on all of them, or a script's classic fragment could be served as the page (security
    review). It reads only what this request already worked out (the memo `current_ui` leaves) and never asks the
    database: it runs on error answers too, some of them with a session that must not be touched (the 429's)."""
    if response.mimetype == 'text/html' and has_request_context() and flask.request.environ.get(_MEMO) == MODERN:
        response.vary.update(PAGE_HEADERS)
    return response


def rendering_modern() -> bool:
    """Whether a page is being rendered as a modern page right now (inside `render_modern`)."""
    return has_request_context() and bool(flask.request.environ.get(_RENDERING))


def modern_name(template: str, parent) -> str:
    """What name `template`, extended, included or imported by `parent`, means on a modern page: the shell for a
    classic base, and the name itself otherwise. Names inside the modern tree are never changed."""
    if isinstance(parent, str) and parent.startswith(MODERN_DIR):
        return template
    return SHELL if _CLASSIC_BASE.fullmatch(template) else template


# --- Scores (MU23)

SCORE_SETTINGS = ('always', 'after_vote')


def scores_setting(domain=None) -> str:
    """The domain's `show_scores`: 'always' (as classic shows them) unless it is set to 'after_vote'."""
    value = effective(domain or storefront.current_storefront()).get('show_scores')
    return value if value in SCORE_SETTINGS else 'always'


def score_visible(item, voted: bool) -> bool:
    """Whether a modern page may show `item`'s (a post's or a comment's) score to this viewer: always, or under
    'after_vote' once they have voted on it, and to its author and its community's moderators. A hidden score must
    leave no trace in the page, so templates test this before writing the number anywhere, labels included."""
    if voted or scores_setting() == 'always':
        return True
    if not current_user.is_authenticated:
        return False
    return item.user_id == current_user.id or item.community_id in utils.moderating_communities_ids(current_user.id)


# --- What the chrome shows

MODES = ('community', 'microblog', 'tube')
MODE_COOKIE = 'mode'   # the viewer's last mode, for pages that belong to no mode (a profile, search, settings)
_MODE = 'pf.mode'      # the request environ key: (mode, where it came from)


def claim_mode(mode: str) -> str:
    """A page whose subject has a home mode says so (spec §4.3, Q5): a microblog post's page is in Microblog mode
    whatever mode the viewer came from. Called from the template before the chrome renders; answers ''."""
    if mode in MODES and has_request_context():
        flask.request.environ[_MODE] = (mode, 'page')
    return ''


def _surface_mode(path: str) -> str | None:
    """The mode a path is a surface of, or None for a page that belongs to no mode."""
    microblogs = f'/c/{MICROBLOGS_COMMUNITY_NAME}'
    if path == '/tube' or path.startswith('/tube/'):
        return 'tube'
    if path == '/timeline' or path.startswith('/timeline/') or path == microblogs or path.startswith(microblogs + '/') \
            or path.startswith(microblogs + '@'):
        return 'microblog'
    if path in ('/', '/home') or path.startswith('/home/') or path.startswith('/c/'):
        return 'community'
    return None


def current_mode() -> str:
    """The mode the page is in, for the mode pill (MU24) and the rail: what the page claimed, else the surface its
    path is, else the viewer's last mode (a cookie, read through an allow-list), else Community."""
    if not has_request_context():
        return 'community'
    claimed = flask.request.environ.get(_MODE)
    if claimed:
        return claimed[0]
    surface = _surface_mode(flask.request.path)
    if surface:
        flask.request.environ[_MODE] = (surface, 'page')
        return surface
    # A visitor's pages may be cached for everyone (Cache-Control public, and no Vary: Cookie for them, see
    # StripCookieVaryForAnonymous), so their layout never depends on a cookie: the last mode is a member's alone
    remembered = flask.request.cookies.get(MODE_COOKIE) if current_user.is_authenticated else None
    return remembered if remembered in MODES else 'community'


def remember_mode(response):
    """An after_request hook: a modern HTML page that is a mode's surface remembers that mode for the pages that belong
    to none. Session-length, like the `ui` cookie; set only when it changes."""
    claimed = flask.request.environ.get(_MODE) if has_request_context() else None
    # status first: an error answer (a 429's) never reaches current_user and its session; a public answer, one a
    # shared cache may keep, never carries a Set-Cookie for the next visitor (security review)
    if (claimed and response.mimetype == 'text/html' and response.status_code == 200
            and 'public' not in (response.headers.get('Cache-Control') or '')
            and current_user.is_authenticated and flask.request.cookies.get(MODE_COOKIE) != claimed[0]):
        response.set_cookie(MODE_COOKIE, claimed[0], httponly=True, samesite='Lax',
                            secure=flask.current_app.config.get('SESSION_COOKIE_SECURE', False))
    return response


def viewer_font_scale() -> float | None:
    """The text size the viewer picked with the classic font size control (its `fontSize` cookie, a multiple of the
    default), as a percentage; None when unset or not a sensible number. The cookie is the browser's to send, so
    anything in it is untrusted: it reaches the page only as a number this function made."""
    if not has_request_context():
        return None
    raw = request.cookies.get('fontSize')
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not 0.5 <= value <= 3:   # NaN and the infinities fail this too
        return None
    return round(value * 100, 2)


def _field_html(value):
    from app.profiles import field_html
    return field_html(value)


def page_language() -> str:
    """Every page's <html lang>: the member's interface language, else the request's locale, else English. A member who
    never chose one used to get lang="None", which screen readers take as a language code."""
    chosen = current_user.interface_language if has_request_context() and current_user.is_authenticated else None
    return chosen or (getattr(flask.g, 'locale', None) if has_request_context() else None) or 'en'


def is_microblog_post(post) -> bool:
    """Whether a post's home mode is Microblog (spec §4.1, §4.3): it is in a microblogs community."""
    return post.community is not None and post.community.kind == COMMUNITY_KIND_MICROBLOGS


def viewer_reply_ancestors(reply) -> list:
    """The replies above `reply` the viewer may see, top-down (app.reads.timeline.reply_ancestors)."""
    from app.reads.timeline import reply_ancestors   # the reads import app.utils, which imports this module
    return reply_ancestors(reply, current_user.get_id() if has_request_context() else None)


def sees_deleted(item) -> bool:
    """Whether the viewer sees a deleted post's or reply's author and words: staff only, as _post_full.html's
    `sees_deleted_original` (D1085). True for anything not deleted."""
    if not item.deleted:
        return True
    if not current_user.is_authenticated:
        return False
    community = item.community
    return bool(community.is_moderator() or community.is_owner() or
                utils.user_access('administer all communities', current_user.get_id(), on=item) or
                utils.user_access('remove and restore content', current_user.get_id(), on=item))


def shows_bio(person) -> bool:
    """Whether the viewer is shown a person's bio and fields: the profile page's rule, for every place that shows them
    (a local person banned from posting shows none but to themselves and admins; an untrusted new account's only to
    members, so link spam does not reach visitors and search engines)."""
    viewer_id = current_user.get_id()
    own_or_admin = person.id == viewer_id or utils.user_access('administer all users', viewer_id, on=person)
    gated = own_or_admin or not (person.is_local() and person.ban_posts)
    return bool(gated and (person.trustworthy() or current_user.is_authenticated))


def viewer_content_filters() -> dict:
    """The viewer's keyword filters for posts, for pages whose route does not pass them."""
    return utils.user_filters_posts(current_user.id) if has_request_context() and current_user.is_authenticated else {}


def duration_label(seconds) -> str:
    """A duration as a player shows it: 4:05, 1:02:03. '' for none or nonsense (it is a peer's or a probe's number)."""
    try:
        total = int(seconds)
    except (TypeError, ValueError):
        return ''
    if total < 0 or total > 360000:
        return ''
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes}:{secs:02d}'


def _tube():
    import app.reads.tube as tube   # the reads import app.utils, which imports this module
    return tube


def is_tube_post(post) -> bool:
    return _tube().is_tube_post(post)


def is_audio_post(post) -> bool:
    return _tube().is_audio(post)


def watch_page(post) -> bool:
    """Whether a post's page is a watch page: it is in the lens and Tube is its home mode (Q5)."""
    return _tube().is_tube_post(post) and _tube().home_mode_tube(post)


_STAMP = re.compile(r'(?<![\w:/.])(?:(\d{1,2}):)?([0-5]?\d):([0-5]\d)(?![\w:])')
_PIECES = re.compile(r'(<[^>]*>)')


def link_timestamps(body_html) -> markupsafe.Markup:
    """Times like 2:14 or 1:02:03 in a video's or an episode's text, made links that start the player there (?t=, and
    player.js seeks without leaving the page). Only text between tags changes, never a tag or an attribute, and
    never text already inside a link: the HTML was sanitised before, and stays as it was."""
    pieces, out, in_link = _PIECES.split(str(body_html or '')), [], 0
    for piece in pieces:
        if piece.startswith('<'):
            name = piece[1:].lstrip('/').split(None, 1)[0].rstrip('>').lower() if len(piece) > 2 else ''
            if name == 'a':
                in_link += -1 if piece.startswith('</') else 1
            out.append(piece)
        elif in_link > 0:
            out.append(piece)
        else:
            out.append(_STAMP.sub(_stamp_link, piece))
    return markupsafe.Markup(''.join(out))


def _stamp_link(match) -> str:
    hours, minutes, seconds = match.groups()
    total = (int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)
    return f'<a class="m-time" href="?t={total}" data-t="{total}">{match.group(0)}</a>'


def start_time() -> int | None:
    """`?t=` as whole seconds within a day's length, or None: the browser's, so bounded."""
    raw = flask.request.args.get('t', '') if has_request_context() else ''
    return int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 6 and int(raw) <= 360000 else None


def video_sources(post) -> list[tuple[str, str]]:
    """The files a player may choose between, as (url, mime): an upload's own file then its smaller renditions, or a
    remote file's URL. Embeds have none."""
    from app.models import media_of, rendition_name, renditions_of   # app.models imports app.utils, which imports this
    media = media_of(post) or {}
    url = post.url or ''
    if media.get('status') == 'ready':
        mime = media.get('mime') if str(media.get('mime') or '').startswith('video/') else 'video/mp4'
        return [(url, mime)] + [(rendition_name(url, copy['side']), 'video/mp4') for copy in renditions_of(post)]
    lowered = url.lower().split('?')[0]
    if lowered.endswith(('.mp4', '.webm', '.mov', '.m4v')):
        return [(url, 'video/webm' if lowered.endswith('.webm') else 'video/mp4')]
    return []


def post_captions(post) -> list:
    from app.models import MediaCaption
    return MediaCaption.query.filter_by(post_id=post.id).order_by(MediaCaption.label, MediaCaption.id).all()


def viewer_caption(captions):
    """The caption track in the viewer's language, else the first: the default track and the transcript's source."""
    if not captions:
        return None
    language = str(getattr(flask.g, 'locale', '') or '').split('_')[0].lower() if has_request_context() else ''
    return next((c for c in captions if c.language.split('-')[0].lower() == language), captions[0])


def transcript_of(caption) -> list:
    from app.media_captions import CaptionError, transcript
    try:
        return transcript(caption.vtt)
    except CaptionError:   # stored cleaned, so only a row edited by hand reaches here
        return []


def is_tube_community(community) -> bool:
    return _tube().is_tube_community(community)


def pinned_by_me(post) -> bool:
    from app.models import ProfilePin
    return ProfilePin.query.filter_by(user_id=current_user.id, post_id=post.id).first() is not None


def post_pinnable(post) -> bool:
    from app.profiles import pinnable
    return pinnable(post, current_user)


def my_profile_items() -> dict:
    """The signed-in person's pins (with their posts) and featured items, for their edit page."""
    from app.models import Community, Feed, Post
    from app.profiles import features_of, pins_of, visible_target
    pins = [(pin, utils.db.session.get(Post, pin.post_id)) for pin in pins_of(current_user)]
    features = []
    for item in features_of(current_user):
        model = {'post': Post, 'community': Community, 'feed': Feed}.get(item.kind)
        target = utils.db.session.get(model, item.target_id) if model and item.target_id else None
        # a target the owner may no longer see (a community gone private) is named no more, even to them
        features.append((item, target if visible_target(item.kind, target, current_user) else None))
    return {'pins': pins, 'features': features}


_FLAIR_HEX = re.compile(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})')
PALETTE_SLOTS = 8


def _rgb(value) -> tuple | None:
    if not isinstance(value, str) or not _FLAIR_HEX.fullmatch(value.strip()):
        return None
    digits = value.strip()[1:]
    if len(digits) == 3:
        digits = ''.join(digit * 2 for digit in digits)
    return tuple(int(digits[index:index + 2], 16) for index in (0, 2, 4))


def flair_look(flair) -> dict:
    """How a flair chip is coloured (plan P5 task 5; spec §7): its own text and background colours when both are
    colours and meet 4.5:1; otherwise a slot of the community's flair palette (`m-flair-<n>`, by the flair's id),
    whose contrast with text every published token set has passed. A stored colour is never written into the page
    unless it is a plain hex colour, so nothing else reaches the style attribute."""
    from app.tokens.validate import ratio
    text, background = _rgb(flair.text_color), _rgb(flair.background_color)
    if text is not None and background is not None and ratio(text, background) >= 4.5:
        return {'class': '', 'style': f'color: {flair.text_color.strip()}; background-color: '
                                      f'{flair.background_color.strip()}'}
    return {'class': f' m-flair-{(flair.id or 0) % PALETTE_SLOTS + 1}', 'style': ''}


def community_look(community) -> dict:
    """What the modern community page takes from its moderators' appearance choices (plan P5 task 4): the header
    style, the banner's description and focal point, the sidebar's shown boxes in order, and the default mode. A remote
    community has none (MU9)."""
    from app.community_look import DEFAULT_LOOK, SIDEBAR_BOXES, default_mode, look_of, shown_boxes
    if not community.is_local():
        return dict(DEFAULT_LOOK, boxes=list(SIDEBAR_BOXES), mode=None)
    return dict(look_of(community), boxes=shown_boxes(community, current_user), mode=default_mode(community))


def _merged_theme_owner(community, members):
    from app.merged_theme import theme_owner
    return theme_owner(community, members)


def _merged_theme_form(members) -> dict | None:
    """For the merged page's members disclosure: the choice and the options, for those who may set it."""
    from app.merged_theme import current_choice, may_choose
    if len(members or []) < 2 or not may_choose(current_user):
        return None
    return {'choice': current_choice(members)}


def _postable_members(members):
    from app.merged_theme import postable
    return postable(members or [], current_user)


def _context_banner(context):
    from app.tokens import context_banner
    return context_banner(context)


def _token_preview_bridge() -> dict | None:
    from app.tokens.preview import bridge
    return bridge()


def _customize_link(kind: str, owner_id) -> str | None:
    from app.tokens.customizer import customize_link
    return customize_link(kind, owner_id)


def may_edit_theme(kind: str, owner_id) -> bool:
    """Whether the viewer may edit owner (`kind`, `owner_id`)'s token set: links to the editor show only then (the
    editor asks again)."""
    from app.tokens.sets import may_edit
    return has_request_context() and may_edit(kind, owner_id, current_user)


def profile_view(owner) -> dict:
    """What the profile page shows of its owner's customization, for the viewer: style, layout, pins, featured."""
    from app.profiles import features_for, layout_for, pinned_posts_for, style_of
    viewer = current_user if has_request_context() and current_user.is_authenticated else None
    return {'style': style_of(owner), 'layout': layout_for(owner, viewer),
            'pins': pinned_posts_for(owner, viewer), 'features': features_for(owner, viewer)}


def tube_up_next(post) -> list:
    return _tube().up_next(current_user if has_request_context() and current_user.is_authenticated else None, post)


def media_chapters(post) -> list:
    from app.media_captions import chapters_of
    return chapters_of(post)


def boostable(post) -> bool:
    """Whether the post's boost can reach other servers (app.shared.tasks.boosts.boostable), for the boost control."""
    from app.shared.tasks.boosts import boostable as can_reach   # the tasks import app.ui's importers
    return can_reach(post)


def register_template_globals(app) -> None:
    """The names the modern templates read, set once by register_request_hooks."""
    app.jinja_env.globals.update(ui=current_ui, ui_mode=current_mode, viewer_font_scale=viewer_font_scale,
                                 token_stylesheets=tokens.token_stylesheets, microblogs_name=MICROBLOGS_COMMUNITY_NAME,
                                 modern_offered=modern_offered, score_visible=score_visible,
                                 page_language=page_language, claim_mode=claim_mode,
                                 boostable=boostable, is_microblog_post=is_microblog_post,
                                 reply_ancestors=viewer_reply_ancestors, sees_deleted=sees_deleted, shows_bio=shows_bio,
                                 viewer_content_filters=viewer_content_filters, duration_label=duration_label,
                                 is_tube_post=is_tube_post, is_audio_post=is_audio_post, watch_page=watch_page,
                                 start_time=start_time, video_sources=video_sources, post_captions=post_captions,
                                 viewer_caption=viewer_caption, transcript_of=transcript_of, tube_up_next=tube_up_next,
                                 media_chapters=media_chapters, is_tube_community=is_tube_community,
                                 pinned_by_me=pinned_by_me, post_pinnable=post_pinnable,
                                 my_profile_items=my_profile_items, profile_view=profile_view,
                                 may_edit_theme=may_edit_theme, community_look=community_look,
                                 flair_look=flair_look, customize_link=_customize_link,
                                 token_preview_bridge=_token_preview_bridge,
                                 merged_theme_owner=_merged_theme_owner, merged_theme_form=_merged_theme_form,
                                 postable_members=_postable_members, context_banner=_context_banner)
    app.jinja_env.filters['field_html'] = lambda value: _field_html(value)
    app.jinja_env.filters['timestamps'] = link_timestamps
    app.jinja_env.tests['is_microblog_post'] = is_microblog_post   # for select() and reject() over posts
    app.after_request(vary_on_page)
    app.after_request(remember_mode)


# Modules that call Flask's render_template themselves, not app.utils.render_template, and so always render classic.
# A test fails when this list and the code disagree, so a new direct caller is a decision, not an accident.
DIRECT_RENDERERS = {
    'app/admin/roles_routes.py': 'admin role pages; classic until they are ported',
    'app/admin/util.py': 'emails',
    'app/auth/oauth_util.py': 'OAuth authorise pages; classic until they are ported',
    'app/cli.py': 'emails',
    'app/community/routes.py': 'emails and htmx fragments',
    'app/email.py': 'emails',
    'app/errors/handlers.py': 'error pages, which can render before a request is set up',
    'app/main/routes.py': 'emails',
    'app/messaging/render.py': 'emails',
    'app/payments/shortcodes.py': 'a fragment inside CMS pages',
    'app/shared/community.py': 'emails and an htmx fragment',
    'app/tag/routes.py': 'an htmx fragment',
    'app/ui.py': 'this module: the modern UI itself',
    'app/utils.py': 'render_template itself',
}
