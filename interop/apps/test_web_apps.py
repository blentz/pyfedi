"""The PieFed-capable web apps, driven in Chromium (Playwright) as alice: log in, show the seeded post in c/apps, and
comment on it. Each comment carries a marker unique to the app and run, found afterwards through PieFed's own API.

Each app is the newest image its project publishes (run.sh records which: results/images.txt), served by Caddy on a
name of its own. The browser trusts the harness CA by ignoring certificate errors: Chromium reads no CA bundle file,
and the apps' TLS handling is not under test (their Android builds are, against a system CA). Selectors are the
accessible names the apps give their controls, so a renamed button fails here with what the screen showed instead.
"""
import os
import re
from datetime import datetime
from urllib.parse import quote

import pytest
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout, expect, sync_playwright

from interop.apps import checks, steps
from interop.apps.conftest import ALICE, DORA_COMMENT, DORA_REPLY, FLAIR, JOIN_COMMUNITY, JOIN_TITLE, MESSAGE, \
    MOD_COMMUNITY, MORE, NSFW_TITLE, POLL_TITLE, SEED_TITLE, find_comment, marker, png, status_id
from interop.apps.matrix import RESULTS, load_matrix

MATRIX = load_matrix()
TIMEOUT = 30_000


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


def new_page(browser) -> Page:
    """A page in a context of its own: nothing an earlier try stored carries over."""
    # a phone-sized window: the apps are mobile-first, and their desktop layouts hide controls behind other menus
    context = browser.new_context(ignore_https_errors=True, viewport={'width': 412, 'height': 915})
    context.set_default_timeout(TIMEOUT)
    page = context.new_page()
    # what went wrong underneath the screen, written beside a failed step's screenshot
    page.trouble = []
    page.on('console', lambda message: message.type == 'error' and page.trouble.append(f'console: {message.text}'))
    page.on('requestfailed', lambda request: page.trouble.append(
        f'failed: {request.method} {request.url} {request.failure}'))
    page.on('response', lambda response: (response.status >= 400 or 'piefed.test' in response.url)
            and page.trouble.append(f'{response.status}: {response.request.method} {response.url}'))
    return page


def _screenshot(page: Page, name: str):
    def capture(step):
        RESULTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(RESULTS / f'{name}-{step}.png'))
        stored = page.evaluate('Object.keys(localStorage).map(k => k + "=" + localStorage.getItem(k).slice(0, 300))')
        try:   # what the screen offered, by role and name: what a driver's locators are written against
            tree = page.locator('body').aria_snapshot()
        except Exception as error:
            tree = f'(no accessibility snapshot: {error})'
        (RESULTS / f'{name}-{step}.log').write_text('\n'.join([f'at: {page.url}', *page.trouble, *stored, '--- screen',
                                                               tree]) + '\n')
    return capture


def _on_screen(page: Page) -> str:
    return page.locator('body').aria_snapshot()[:1500]


class WebDriver:
    """What every web driver shares: each step loads the pages it needs itself; a failed login is tried again in a
    fresh browser context, with nothing stored (steps.py)."""

    def __init__(self, page: Page, base: str, world: dict, browser=None, pages: list | None = None):
        self.page, self.base, self.world, self.browser, self.pages = page, base, world, browser, pages

    def recover(self, step):
        if step == 'login' and self.browser is not None:
            self.page = new_page(self.browser)
            if self.pages is not None:
                self.pages.append(self.page)


class Voyager(WebDriver):
    """Voyager (aeharding/voyager): Ionic. Accounts tab > Get Started > Log In > server > (PieFed's experimental-support
    alert) > credentials > Confirm. A post's page is /posts/piefed.test/c/<community>/comments/<id>: the post's Upvote,
    Downvote, Save and Reply, and each comment's "Open comment options", an action sheet (Upvote, Reply, Save, Report,
    and Edit and Delete for one's own). It has no poll, gallery or event view (matrix.json)."""

    def login(self):
        page = self.page
        page.goto(self.base + '/', wait_until='networkidle')
        # Ionic can take the tab's click before its router is ready and stay on Posts (2026-11-15, twice in one run,
        # retry included): click again, a bounded number of times, until the accounts page shows
        get_started = page.get_by_role('button', name='Get Started')
        for attempt in range(3):
            page.get_by_role('tab', name='piefed.test').click()
            try:
                get_started.wait_for(timeout=10_000)
                break
            except PlaywrightTimeout:
                if attempt == 2:
                    raise
        get_started.click()
        page.get_by_role('button', name='Log In', exact=True).click()
        page.get_by_role('searchbox', name='search text').first.fill('piefed.test')
        page.get_by_role('button', name='Next').click()
        page.get_by_role('button', name='I understand').click()   # "Piefed support is experimental"
        page.get_by_role('textbox', name='Username or email').fill(ALICE[0])
        page.get_by_role('textbox', name='Password').fill(ALICE[1])
        page.get_by_role('button', name='Confirm').click()
        expect(page.get_by_text('alice@piefed.test').first).to_be_visible()
        return 'logged in as alice@piefed.test'

    def _go(self, path: str):
        self.page.goto(self.base + path, wait_until='networkidle')

    def _post(self, post: dict, community: str = 'apps'):
        self._go(f"/posts/piefed.test/c/{community}/comments/{post['id']}")
        expect(self.page.get_by_text(post['title']).first).to_be_visible()

    def _sheet(self, item: str):
        """A button of the open action sheet (Ionic keeps closed sheets in the DOM: the shown one's)."""
        self.page.locator('ion-action-sheet:not(.overlay-hidden)').get_by_role('button', name=item, exact=True).click()

    def _comment_options(self, text: str):
        holder = self.page.get_by_text(text, exact=True).first.locator(
            'xpath=ancestor::*[.//button[@aria-label="Open comment options"]][1]')
        holder.get_by_role('button', name='Open comment options').first.click()

    def _compose(self, title: str, text: str):
        """The open composer sheet (a reply's or an edit's): its contenteditable editor and its submit."""
        modal = self.page.locator('ion-modal.show-modal').filter(has_text=title)
        modal.locator('[contenteditable="true"]').fill(text)
        modal.locator('ion-button[type="submit"]').click()

    def view(self):
        self._go('/posts/piefed.test/c/apps')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'c/apps lists the seeded post'

    def home(self):
        self._go('/posts/piefed.test/home')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'its home feed, her subscriptions, shows the seeded post'

    def search(self):
        self._go(f'/search/posts/{quote(SEED_TITLE[:20])}')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'its post search finds the seeded post'

    def comment(self):
        page, text = self.page, marker('voyager-web')
        self._post(self.world['seed'])
        page.get_by_role('button', name='Reply').first.click()
        self._compose('New Comment', text)
        expect(page.get_by_text(text).first).to_be_visible()
        self.commented = text
        checks.comment_with(self.world['seed']['id'], text)
        return f'commented {text!r} on the seeded post; PieFed has it'

    def reply(self):
        text = marker('voyager-web-reply')
        self._post(self.world['seed'])
        self._comment_options(DORA_COMMENT)
        self._sheet('Reply')
        self._compose('New Comment', text)
        checks.comment_with(self.world['seed']['id'], text, parent=self.world['dora_comment']['id'])
        return f"replied {text!r} to dora's comment; PieFed has it under it"

    def vote_post(self):
        self._post(self.world['seed'])
        self.page.get_by_role('button', name='Upvote').locator('visible=true').first.click()
        checks.post_vote(self.world['alice_id'], self.world['seed']['id'])
        return 'upvoted the seeded post; PieFed counts it'

    def vote_comment(self):
        self._post(self.world['seed'])
        self._comment_options(DORA_COMMENT)
        self._sheet('Upvote')
        checks.comment_vote(self.world['alice_id'], self.world['dora_comment']['id'])
        return "upvoted dora's comment from its options; PieFed counts it"

    def save(self):
        self._post(self.world['seed'])
        self.page.get_by_role('button', name='Save').locator('visible=true').first.click()
        checks.saved(self.world['alice_id'], self.world['seed']['id'])
        return 'saved the seeded post; it is in her saved posts'

    def _own_comment(self):
        text = getattr(self, 'commented', None)
        assert text, 'no comment of its own to change'
        self._post(self.world['seed'])
        return text, checks.comment_with(self.world['seed']['id'], text)

    def _gone_already(self, step: str) -> str | None:
        """A first try that deleted and then missed its confirmation leaves nothing to delete on the second: the app
        did it, which PieFed shows."""
        comment = getattr(self, 'comment_id', None)
        if comment and checks.rows('SELECT 1 FROM post_reply WHERE id = %s AND deleted = true', comment):
            return f'{step}: its first try deleted it; PieFed has removed it'
        return None

    def edit_comment(self):
        text, comment = self._own_comment()
        edited = text + '-edited'
        self._comment_options(text)
        self._sheet('Edit')
        modal = self.page.locator('ion-modal.show-modal').last
        modal.locator('[contenteditable="true"]').fill(edited)
        modal.locator('ion-button[type="submit"]').click()
        checks.comment_body(comment, edited)
        self.commented = edited
        return f'edited its comment to {edited!r}; PieFed has the new text'

    def delete_comment(self):
        if done := self._gone_already('delete-comment'):
            return done
        text, comment = self._own_comment()
        self.comment_id = comment
        self._comment_options(text)
        self._sheet('Delete')
        confirm = self.page.locator('ion-alert:not(.overlay-hidden), ion-action-sheet:not(.overlay-hidden)')
        confirm.get_by_role('button', name=re.compile('^(Delete|Yes)')).last.click()
        checks.comment_gone(comment)
        return 'deleted its comment; PieFed has removed it'

    def profile(self):
        self._go('/posts/piefed.test/u/dora')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return "dora's profile shows her post"

    def inbox(self):
        self._go('/inbox/comment-replies')
        expect(self.page.get_by_text(DORA_REPLY).first).to_be_visible()
        return "its comment replies show dora's reply to alice's comment"

    def read_message(self):
        self._go('/inbox/messages')
        self.page.get_by_role('heading', name='dora').first.click()
        expect(self.page.get_by_text(MESSAGE).first).to_be_visible()
        return f'it opens the conversation with dora and shows {MESSAGE!r}'

    def send_message(self):
        page, text = self.page, marker('voyager-web-message')
        self._go('/inbox/messages')
        page.get_by_role('heading', name='dora').first.click()
        page.get_by_role('textbox').last.fill(text)
        page.get_by_role('button', name=re.compile('^Send', re.I)).last.click()
        checks.message_to(self.world['alice_id'], self.world['dora_id'], text)
        return f'messaged dora {text!r} in their conversation; she has it'

    def report(self):
        page, text = self.page, marker('voyager-web-report')
        self._post(self.world['seed'])
        page.get_by_role('button', name='More options').locator('visible=true').last.click()
        self._sheet('Report')
        page.locator('ion-alert:not(.overlay-hidden)').locator('input, textarea').first.fill(text)
        page.locator('ion-alert:not(.overlay-hidden)').get_by_role('button', name=re.compile('^(Submit|Report|OK)')).click()
        checks.reported_post(self.world['alice_id'], self.world['seed']['id'])
        return 'reported the seeded post; its moderators have the report'

    def flair(self):
        self._post(self.world['flair_post'], MORE)
        expect(self.page.get_by_text(FLAIR, exact=True).first).to_be_visible()
        return f'the post shows its flair {FLAIR!r}'

    def moderate(self):
        page = self.page
        self._post(self.world['mod_post'], MOD_COMMUNITY)
        page.get_by_role('button', name='Moderator actions').locator('visible=true').first.click()
        self._sheet('Remove')
        dialog = page.locator('ion-alert:not(.overlay-hidden), ion-action-sheet:not(.overlay-hidden)')
        reason = dialog.locator('input, textarea')
        if reason.count():
            reason.first.fill('Removed by the interop harness')
        dialog.get_by_role('button', name=re.compile('^(Remove|Confirm|OK|Submit)')).last.click()
        checks.post_gone(self.world['mod_post']['id'])
        return f"removed dora's post from {MOD_COMMUNITY} as its moderator; PieFed has removed it"


class Blorp(WebDriver):
    """Blorp (blorp-labs/blorp): the account menu > Login / Signup / Change instance (the default instance is
    piefed.test, REACT_APP_DEFAULT_INSTANCE) > credentials > Sign In. Comments in a rich-text sheet. Its vote buttons
    are icons whose SVG carries the label (upvote on a post, Upvote on a comment); a post's other actions are under
    "Post actions", a comment's under "Comment actions". Its post pages are named by the post's ActivityPub id, so the
    driver reaches them by their title in their community."""

    def login(self):
        page = self.page
        page.goto(self.base + '/', wait_until='networkidle')
        page.get_by_role('button', name='Open account/app settings menu').click()
        page.get_by_role('button', name='Login / Signup / Change instance').click()
        expect(page.get_by_text('Login to piefed.test')).to_be_visible()
        page.get_by_role('textbox', name='Username').fill(ALICE[0])
        page.get_by_role('textbox', name='Enter password').fill(ALICE[1])
        page.get_by_role('button', name='Sign In').click()
        page.get_by_role('button', name='Open account/app settings menu').click()
        expect(page.get_by_text('alice').first).to_be_visible()
        page.keyboard.press('Escape')
        return 'logged in as alice'

    def _community(self, name: str):
        self.page.goto(f'{self.base}/home/c/{name}@piefed.test', wait_until='networkidle')

    def _post(self, post: dict, community: str = 'apps'):
        self._community(community)
        self.page.get_by_text(post['title'], exact=True).first.click()
        expect(self.page.get_by_role('button', name='Add a comment...')).to_be_visible()

    def _comment(self, text: str):
        return self.page.get_by_text(text, exact=True).first.locator(
            'xpath=ancestor::*[.//button[@aria-label="Comment actions"]][1]')

    def _menu(self, button: str, item: str, within=None):
        (within or self.page).get_by_role('button', name=button).first.click()
        self.page.get_by_role('menuitem', name=item).or_(self.page.get_by_role('button', name=item, exact=True)).last.click()

    def view(self):
        self._community('apps')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'c/apps lists the seeded post'

    def comment(self):
        page, text = self.page, marker('blorp-web')
        self._post(self.world['seed'])
        page.get_by_role('button', name='Add a comment...').click()
        # a TipTap editor, rendered in a portal outside the sheet's dialog element
        page.locator('.ProseMirror[contenteditable="true"]').last.fill(text)
        page.get_by_role('button', name='Confirm', exact=True).last.click()
        expect(page.get_by_text(text).first).to_be_visible()
        self.commented = text
        checks.comment_with(self.world['seed']['id'], text)
        return f'commented {text!r} on the seeded post; PieFed has it'

    def reply(self):
        page, text = self.page, marker('blorp-web-reply')
        self._post(self.world['seed'])
        self._comment(DORA_COMMENT).get_by_role('button', name='Reply').first.click()
        page.locator('.ProseMirror[contenteditable="true"]').last.fill(text)
        page.get_by_role('button', name='Confirm', exact=True).last.click()
        checks.comment_with(self.world['seed']['id'], text, parent=self.world['dora_comment']['id'])
        return f"replied {text!r} to dora's comment; PieFed has it under it"

    def vote_post(self):
        self._post(self.world['seed'])
        self.page.locator('button:has(svg[aria-label="upvote"])').first.click()
        checks.post_vote(self.world['alice_id'], self.world['seed']['id'])
        return 'upvoted the seeded post; PieFed counts it'

    def vote_comment(self):
        self._post(self.world['seed'])
        self._comment(DORA_COMMENT).locator('button:has(svg[aria-label="Upvote"])').first.click()
        checks.comment_vote(self.world['alice_id'], self.world['dora_comment']['id'])
        return "upvoted dora's comment; PieFed counts it"

    def save(self):
        self._post(self.world['seed'])
        self._menu('Post actions', 'Save post')
        checks.saved(self.world['alice_id'], self.world['seed']['id'])
        return 'saved the seeded post from its actions; it is in her saved posts'

    def _create(self, title: str, kind: str = 'Text', body: str = '', url: str = '', image: bool = False,
                nsfw: bool = False):
        page = self.page
        page.goto(self.base + '/create_post', wait_until='networkidle')
        page.get_by_role('button', name=re.compile(r'@piefed\.test \d+ members')).first.click()
        page.get_by_role('textbox').last.fill('apps')
        page.get_by_text('apps@piefed.test', exact=True).first.click()
        page.get_by_role('radio', name=kind).check()
        page.get_by_role('textbox', name='Title').fill(title)
        if url:
            page.get_by_role('textbox', name=re.compile('URL|Link', re.I)).first.fill(url)
        if image:
            with page.expect_file_chooser() as chooser:
                page.get_by_role('button', name=re.compile('Upload', re.I)).first.click()
            chooser.value.set_files(files=[{'name': f'{title}.png', 'mimeType': 'image/png', 'buffer': png(320, 240)}])
        if body:
            page.locator('.ProseMirror[contenteditable="true"]').last.fill(body)
        if nsfw:
            page.get_by_role('checkbox', name='NSFW').check()
        page.get_by_role('button', name='Post', exact=True).click()
        return checks.post_titled(title, type='type', url='url')

    def create_post(self):
        title = marker('blorp-web-post')
        found = self._create(title, body='Written in Blorp.')
        self.created = {'id': found[0], 'title': title}
        return f'wrote the text post {title!r}; PieFed has it as post {found[0]}'

    def create_link(self):
        title, url = marker('blorp-web-link'), f"https://example.com/{marker('blorp-web-link')}"
        found = self._create(title, kind='Link', url=url)
        assert found[2] == url, f'PieFed has the post with url {found[2]!r}'
        return f'shared the link {url}; PieFed has it as post {found[0]}'

    def create_image(self):
        title = marker('blorp-web-image')
        found = self._create(title, kind='Image', image=True)
        assert found[1] == 3, f'PieFed has the post as type {found[1]}, not an image post'   # POST_TYPE_IMAGE
        return f'posted a picture as {title!r}; PieFed has it as image post {found[0]}'

    def _own_comment(self):
        text = getattr(self, 'commented', None)
        assert text, 'no comment of its own to change'
        self._post(self.world['seed'])
        return text, checks.comment_with(self.world['seed']['id'], text)

    def _gone_already(self, step: str) -> str | None:
        """A first try that deleted and then missed its confirmation leaves nothing to delete on the second: the app
        did it, which PieFed shows."""
        comment = getattr(self, 'comment_id', None)
        if comment and checks.rows('SELECT 1 FROM post_reply WHERE id = %s AND deleted = true', comment):
            return f'{step}: its first try deleted it; PieFed has removed it'
        return None

    def edit_comment(self):
        text, comment = self._own_comment()
        edited = text + '-edited'
        self._menu('Comment actions', 'Edit', within=self._comment(text))
        self.page.locator('.ProseMirror[contenteditable="true"]').last.fill(edited)
        self.page.get_by_role('button', name=re.compile('^(Confirm|Save)$')).last.click()
        checks.comment_body(comment, edited)
        self.commented = edited
        return f'edited its comment to {edited!r}; PieFed has the new text'

    def delete_comment(self):
        if done := self._gone_already('delete-comment'):
            return done
        text, comment = self._own_comment()
        self.comment_id = comment
        self._menu('Comment actions', 'Delete', within=self._comment(text))
        confirm = self.page.get_by_role('button', name=re.compile('^(Delete|Confirm|Yes)$'))
        if confirm.count():
            confirm.last.click()
        checks.comment_gone(comment)
        return 'deleted its comment; PieFed has removed it'

    def join(self):
        self._community(JOIN_COMMUNITY)
        self.page.get_by_role('button', name='Join', exact=True).click()
        checks.member(self.world['alice_id'], self.world['join_community']['id'])
        return f'joined {JOIN_COMMUNITY}; PieFed has alice as a member'

    def leave(self):
        self._community(JOIN_COMMUNITY)
        self.page.get_by_role('button', name='Joined', exact=True).click()
        confirm = self.page.get_by_role('button', name=re.compile('^(Leave|Confirm|Yes)$'))
        if confirm.count():
            confirm.last.click()
        checks.not_member(self.world['alice_id'], self.world['join_community']['id'])
        return f'left {JOIN_COMMUNITY}; PieFed has her membership gone'

    def inbox(self):
        self.page.goto(self.base + '/inbox', wait_until='networkidle')
        expect(self.page.get_by_text(DORA_REPLY).first).to_be_visible()
        return "its inbox shows dora's reply to alice's comment"

    def poll(self):
        self._post(self.world['poll'], MORE)
        self.page.get_by_role('radio', name='Yes').locator('visible=true').first.check()
        vote = self.page.get_by_role('button', name=re.compile('^Vote', re.I))
        if vote.count():
            vote.first.click()
        checks.poll_vote(self.world['alice_id'], self.world['poll']['id'])
        return 'voted Yes in the poll; PieFed counts it'

    def flair(self):
        self._post(self.world['flair_post'], MORE)
        expect(self.page.get_by_text(FLAIR, exact=True).first).to_be_visible()
        return f'the post shows its flair {FLAIR!r}'


class Photon(WebDriver):
    """Photon (xyphyn/photon): SvelteKit, its instance fixed to piefed.test as PieFed (PUBLIC_INSTANCE_URL and
    PUBLIC_INSTANCE_TYPE=piefedalpha), so it speaks PieFed's own API. /login > credentials > Log in. A post's page is
    /post/piefed.test/<id>: the post's article (Upvote, Save, More actions) and its comments as list items (Upvote,
    Reply, Actions)."""

    def login(self):
        page = self.page
        page.goto(self.base + '/login', wait_until='networkidle')
        page.get_by_role('textbox', name='Username *').fill(ALICE[0])
        page.get_by_role('textbox', name='Password *').fill(ALICE[1])
        page.get_by_role('button', name='Log in').click()
        page.wait_for_url(lambda url: not url.rstrip('/').endswith('/login'))
        return 'logged in as alice'

    def _go(self, path: str):
        self.page.goto(self.base + path, wait_until='networkidle')

    def _post(self, post: dict):
        self._go(f"/post/piefed.test/{post['id']}")
        expect(self.page.get_by_role('heading', name=post['title'], level=1)).to_be_visible()
        return self.page.locator('main article').first   # the post's own: its body is an article inside it

    def _comment(self, text: str):
        return self.page.get_by_role('listitem').filter(has_text=text).last

    def _menu(self, holder, item: str):
        """`holder`'s More actions (a post) or Actions (a comment) menu, then its item."""
        holder.get_by_role('button', name=re.compile(r'^(More actions|Actions)$')).first.click()
        self.page.locator('[role=menuitem]:visible, button:visible, a:visible').filter(
            has_text=re.compile(item, re.I)).first.click()

    def view(self):
        self._go('/c/apps@piefed.test')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'c/apps lists the seeded post'

    def _choose(self, label: str, value: str):
        """One of its dropdowns (a select named by its label, e.g. Location showing Local), set to `value`."""
        page = self.page
        page.get_by_role('combobox', name=label).select_option(label=value)

    def home(self):
        self._go('/')
        self._choose('Location', 'Subscriptions')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'its frontpage, set to Subscribed, shows the seeded post'

    def search(self):
        self._go(f'/search?q={quote(SEED_TITLE[:20])}')
        expect(self.page.get_by_role('heading', name=SEED_TITLE).first).to_be_visible()
        return 'its search finds the seeded post'

    def comment(self):
        page, text = self.page, marker('photon-web')
        self._post(self.world['seed'])
        page.get_by_role('button', name='Add a comment').click()
        page.get_by_role('textbox', name='Join the conversation').fill(text)
        page.get_by_role('button', name='Submit').click()
        expect(page.get_by_text(text).first).to_be_visible()
        self.commented = text
        checks.comment_with(self.world['seed']['id'], text)
        return f'commented {text!r} on the seeded post; PieFed has it'

    def reply(self):
        page, text = self.page, marker('photon-web-reply')
        self._post(self.world['seed'])
        self._comment(DORA_COMMENT).get_by_role('button', name='Reply').first.click()
        page.get_by_role('textbox').last.fill(text)
        page.get_by_role('button', name='Submit').last.click()
        checks.comment_with(self.world['seed']['id'], text, parent=self.world['dora_comment']['id'])
        return f"replied {text!r} to dora's comment; PieFed has it under it"

    def vote_post(self):
        self._post(self.world['seed']).get_by_role('button', name='Upvote').first.click()
        checks.post_vote(self.world['alice_id'], self.world['seed']['id'])
        return 'upvoted the seeded post; PieFed counts it'

    def vote_comment(self):
        self._post(self.world['seed'])
        self._comment(DORA_COMMENT).get_by_role('button', name='Upvote').first.click()
        checks.comment_vote(self.world['alice_id'], self.world['dora_comment']['id'])
        return "upvoted dora's comment; PieFed counts it"

    def save(self):
        self._post(self.world['seed']).get_by_role('button', name='Save').first.click()
        checks.saved(self.world['alice_id'], self.world['seed']['id'])
        return 'saved the seeded post; it is in her saved posts'

    def _create(self, title: str, body: str = '', url: str = '', image: bool = False, language: str = ''):
        page = self.page
        self._go('/create/post')
        # its community picker shows the last community chosen, apps from the comment's post on; otherwise it is a
        # field to search in
        picker = page.get_by_role('textbox', name='Community *')
        if picker.count():
            picker.fill('apps')
            page.locator('span:text-is("Interop apps"):visible').first.click()   # the suggestion, not a hidden copy
        else:
            expect(page.get_by_text('apps', exact=True).first).to_be_visible()
        page.get_by_role('textbox', name='Title *').fill(title)
        if url:
            page.get_by_role('textbox', name='URL').fill(url)
        if body:
            page.get_by_role('textbox', name='What do you have to say?').fill(body)
        if image:
            with page.expect_file_chooser() as chooser:
                page.get_by_role('button', name='Upload image').click()
            chooser.value.set_files(files=[{'name': f'{title}.png', 'mimeType': 'image/png', 'buffer': png(320, 240)}])
            page.get_by_role('button', name=re.compile('^(Upload|Submit)$')).last.click()
        if language:
            page.get_by_role('button', name='Set language').click()
            page.get_by_role('option', name=language).or_(page.get_by_role('menuitem', name=language)).first.click()
        page.get_by_role('button', name='Submit').last.click()
        return checks.post_titled(title, type='type', url='url', language_id='language_id')

    def create_post(self):
        title = marker('photon-web-post')
        found = self._create(title, body='Written in Photon.')
        self.created = {'id': found[0], 'title': title}
        return f'wrote the text post {title!r}; PieFed has it as post {found[0]}'

    def create_link(self):
        title, url = marker('photon-web-link'), f"https://example.com/{marker('photon-web-link')}"
        found = self._create(title, url=url)
        assert found[2] == url, f'PieFed has the post with url {found[2]!r}'
        return f'shared the link {url}; PieFed has it as post {found[0]}'

    def create_image(self):
        title = marker('photon-web-image')
        found = self._create(title, image=True)
        assert found[1] == 3, f'PieFed has the post as type {found[1]}, not an image post'   # POST_TYPE_IMAGE
        return f'posted a picture as {title!r}; PieFed has it as image post {found[0]}'

    def language(self):
        title = marker('photon-web-language')
        found = self._create(title, body='Écrit dans Photon.', language='Français')
        french = checks.rows("SELECT id FROM language WHERE code = 'fr'")[0][0]
        assert found[3] == french, f'PieFed has the post in language {found[3]}, not French ({french})'
        return f'wrote {title!r} marked French; PieFed has it in French'

    def edit_post(self):
        text = marker('photon-web-edited')
        self._menu(self._post(self.created), 'edit')
        self.page.get_by_role('textbox', name='What do you have to say?').fill(text)
        self.page.get_by_role('button', name=re.compile('^(Save|Submit)$')).last.click()
        checks.post_body(self.created['id'], text)
        return f'edited its post to {text!r}; PieFed has the new text'

    def delete_post(self):
        self._menu(self._post(self.created), 'delete')
        self.page.get_by_role('button', name=re.compile('^(Delete|Confirm|Yes)$')).last.click()
        checks.post_gone(self.created['id'])
        return 'deleted its post; PieFed has removed it'

    def _own_comment(self):
        text = getattr(self, 'commented', None)
        assert text, 'no comment of its own to change'
        self._post(self.world['seed'])
        return text, checks.comment_with(self.world['seed']['id'], text)

    def _gone_already(self, step: str) -> str | None:
        """A first try that deleted and then missed its confirmation leaves nothing to delete on the second: the app
        did it, which PieFed shows."""
        comment = getattr(self, 'comment_id', None)
        if comment and checks.rows('SELECT 1 FROM post_reply WHERE id = %s AND deleted = true', comment):
            return f'{step}: its first try deleted it; PieFed has removed it'
        return None

    def edit_comment(self):
        text, comment = self._own_comment()
        edited = text + '-edited'
        self._menu(self._comment(text), 'edit')
        self.page.get_by_role('textbox').last.fill(edited)
        self.page.get_by_role('button', name=re.compile('^(Save|Submit)$')).last.click()
        checks.comment_body(comment, edited)
        self.commented = edited
        return f'edited its comment to {edited!r}; PieFed has the new text'

    def delete_comment(self):
        if done := self._gone_already('delete-comment'):
            return done
        text, comment = self._own_comment()
        self.comment_id = comment
        self._menu(self._comment(text), 'delete')
        self.page.get_by_role('button', name=re.compile('^(Delete|Confirm|Yes)$')).last.click()
        checks.comment_gone(comment)
        return 'deleted its comment; PieFed has removed it'

    def find_community(self):
        page = self.page
        self._go(f'/search?q={JOIN_COMMUNITY}')
        self._choose('Type', 'Communities')
        page.get_by_role('link', name=re.compile('Interop apps to join')).first.click()
        expect(page.get_by_text(JOIN_TITLE).first).to_be_visible()
        return f'its search finds {JOIN_COMMUNITY}, which opens'

    def join(self):
        self._go(f'/c/{JOIN_COMMUNITY}@piefed.test')
        self.page.get_by_role('button', name='Subscribe', exact=True).click()
        checks.member(self.world['alice_id'], self.world['join_community']['id'])
        return f'joined {JOIN_COMMUNITY}; PieFed has alice as a member'

    def leave(self):
        self._go(f'/c/{JOIN_COMMUNITY}@piefed.test')
        self.page.get_by_role('button', name='Subscribed', exact=True).click()
        confirm = self.page.get_by_role('button', name=re.compile('^(Unsubscribe|Confirm|Yes)$'))
        if confirm.count():
            confirm.last.click()
        checks.not_member(self.world['alice_id'], self.world['join_community']['id'])
        return f'left {JOIN_COMMUNITY}; PieFed has her membership gone'

    def profile(self):
        self._go('/u/dora@piefed.test')
        expect(self.page.get_by_role('heading', name='dora', level=1).first).to_be_visible()
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return "dora's profile shows her post"

    def edit_profile(self):
        text = marker('photon-web-bio')
        self._go('/profile/settings')
        bio = self.page.get_by_role('heading', name='Bio').locator('xpath=following::textarea[1]')
        bio.fill(text)
        self.page.get_by_role('button', name='Save').last.click()
        checks.bio(self.world['alice_id'], text)
        return f'changed her bio to {text!r}; PieFed has it'

    def inbox(self):
        self._go('/inbox')
        expect(self.page.get_by_text(DORA_REPLY).first).to_be_visible()
        return "its inbox shows dora's reply to alice's comment"

    def read_message(self):
        self._go('/inbox/messages')
        self.page.get_by_role('link', name=re.compile(re.escape(MESSAGE))).first.click()
        expect(self.page.get_by_text(MESSAGE).first).to_be_visible()
        return f'it opens the conversation with dora and shows {MESSAGE!r}'

    def send_message(self):
        page, text = self.page, marker('photon-web-message')
        self._go('/u/dora@piefed.test')
        page.get_by_role('button', name='Message').or_(page.get_by_role('link', name='Message')).first.click()
        page.get_by_role('textbox').last.fill(text)
        page.keyboard.press('Enter')
        checks.message_to(self.world['alice_id'], self.world['dora_id'], text)
        return f'messaged dora {text!r}; she has it'

    def block_user(self):
        self._go('/u/gus@piefed.test')
        self._menu(self.page.locator('main'), '^block')
        confirm = self.page.get_by_role('button', name=re.compile('^(Block|Confirm|Yes)$'))
        if confirm.count():
            confirm.last.click()
        checks.blocks_user(self.world['alice_id'], self.world['gus_id'])
        return 'blocked gus from his profile; PieFed has the block'

    def block_community(self):
        self._go(f'/c/{JOIN_COMMUNITY}@piefed.test')
        self._menu(self.page.locator('main'), '^block')
        confirm = self.page.get_by_role('button', name=re.compile('^(Block|Confirm|Yes)$'))
        if confirm.count():
            confirm.last.click()
        checks.blocks_community(self.world['alice_id'], self.world['join_community']['id'])
        return f'blocked {JOIN_COMMUNITY}; PieFed has the block'

    def report(self):
        text = marker('photon-web-report')
        self._menu(self._post(self.world['seed']), 'report')
        self.page.get_by_role('textbox').last.fill(text)
        self.page.get_by_role('button', name=re.compile('^(Report|Submit)$')).last.click()
        checks.reported_post(self.world['alice_id'], self.world['seed']['id'])
        return 'reported the seeded post; its moderators have the report'

    def poll(self):
        self._post(self.world['poll'])
        self.page.locator('label:visible').filter(has_text=re.compile('^\\s*Yes')).first.click()
        self.page.get_by_role('button', name='Submit').locator('visible=true').first.click()
        checks.poll_vote(self.world['alice_id'], self.world['poll']['id'])
        return 'voted Yes in the poll; PieFed counts it'

    def gallery(self):
        self._post(self.world['gallery'])
        expect(self.page.get_by_role('img', name='second').or_(
            self.page.get_by_role('button', name=re.compile('second'))).first).to_be_attached()
        return "the gallery post shows its second picture (alt text 'second')"

    def nsfw(self):
        self._go(f'/c/{MORE}@piefed.test')
        item = self.page.get_by_role('article').filter(has_text=NSFW_TITLE).first
        expect(item.get_by_text('NSFW', exact=True)).to_be_visible()
        self._post(self.world['nsfw'])
        return 'the NSFW post is marked NSFW in the community, and opens'

    def event(self):
        self._post(self.world['event'])
        when = datetime.fromisoformat(self.world['event_start'])
        expect(self.page.get_by_text(when.strftime('%B %-d, %Y')).first).to_be_visible()
        return f"the event post shows its day, {when.strftime('%B %-d, %Y')}"

    def flair(self):
        self._post(self.world['flair_post'])
        expect(self.page.get_by_text(FLAIR, exact=True).first).to_be_visible()
        return f'the post shows its flair {FLAIR!r}'

    def feeds(self):
        self._go('/explore/feeds')
        self.page.get_by_role('link', name=re.compile('Interop apps feed')).first.click()
        expect(self.page.get_by_text(POLL_TITLE).first).to_be_visible()
        return f'the feed apps-feed shows a post of {MORE}'

    def topics(self):
        self._go('/explore/topics')
        self.page.get_by_role('link', name=re.compile('Interop apps topic')).first.click()
        expect(self.page.get_by_text(POLL_TITLE).first).to_be_visible()
        return f'the topic apps-topic shows a post of {MORE}'

    def moderate(self):
        page = self.page
        post = self._post(self.world['mod_post'])
        post.get_by_role('button', name='Moderation').first.click()
        page.get_by_role('menuitem', name=re.compile('^remove', re.I)).or_(
            page.get_by_role('button', name=re.compile('^remove', re.I))).first.click()
        reason = page.get_by_role('textbox')
        if reason.count():
            reason.last.fill('Removed by the interop harness')
        page.get_by_role('button', name=re.compile('^(Remove|Confirm|Submit)$')).last.click()
        checks.post_gone(self.world['mod_post']['id'])
        return f"removed dora's post from {MOD_COMMUNITY} as its moderator; PieFed has removed it"


def piefed_consent(page: Page):
    """PieFed's half of an OAuth login (plan W0.2): its login page, as alice, then the consent page's Allow."""
    page.wait_for_url(lambda url: 'piefed.test/auth/login' in url or 'piefed.test/oauth/authorize' in url)
    if '/auth/login' in page.url:
        page.get_by_role('textbox', name='User name').fill(ALICE[0])
        page.get_by_role('textbox', name='Password').fill(ALICE[1])
        page.get_by_role('button', name='Log In', exact=True).click()
        page.wait_for_url(lambda url: 'piefed.test/oauth/authorize' in url)
    page.get_by_role('button', name='Allow').click()


# Whether any localStorage value names the account, as a JSON string or the whole value, bare or with its domain:
# Mastodon apps keep the signed-in account (and its token) there, which no layout change moves
HOLDS_ACCOUNT = """(name) => {
    const named = new RegExp('(^|")' + name + '(@piefed\\.test)?("|$)');
    return Object.keys(localStorage).some(key => named.test(localStorage.getItem(key) || ''));
}"""


def holds_account(page: Page, name: str):
    page.wait_for_function(HOLDS_ACCOUNT, arg=name, timeout=TIMEOUT)


class Phanpy(WebDriver):
    """Phanpy (cheeaun/phanpy): a static Mastodon app. Log in > instance > PieFed's login and consent in a popup >
    back with a code, which the browser trades for a token at /oauth/token (with PKCE: PieFed's RFC 8414 metadata
    offers S256)."""

    def login(self):
        page = self.page
        page.goto(self.base + '/#/login', wait_until='networkidle')
        page.get_by_role('textbox').first.fill('piefed.test')
        # PieFed's pages open in a popup, which Phanpy watches for the code it comes back with
        with page.expect_popup() as opened:
            page.get_by_role('button', name='Continue with piefed.test').click()
        piefed_consent(opened.value)
        page.wait_for_url(lambda url: url.startswith(self.base) and '?code=' not in url)
        holds_account(page, ALICE[0])
        return 'logged in as alice through OAuth'

    def lists(self):
        # c/apps, which alice joined, is one of her lists (plan W1.2, ruling M2); only comments are added to it, so
        # the seeded post leads it
        self.page.goto(f"{self.base}/#/l/{self.world['community']['id']}", wait_until='networkidle')
        expect(self.page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'the c/apps list shows the seeded post'

    def reply(self):
        # the seeded post's thread, its reply, the marker
        page, text = self.page, marker('phanpy-web')
        # the seeded post's own page: in the list its item's link is covered by its content against a click, and a
        # reply's item quotes the seeded post's title too
        page.goto(f"{self.base}/#/piefed.test/s/{status_id(self.world['seed'])}", wait_until='networkidle')
        # its own Reply, full size: a comment's is `small` and shows on hover only
        page.locator('button.reply-button:not(.small)').first.click()
        page.get_by_role('textbox').last.fill(text)
        page.get_by_role('button', name='Reply').last.click()
        # PieFed's API is the check: Phanpy does not always redraw the thread with the reply it sent
        find_comment(self.world['alice'], self.world['seed']['id'], text, timeout=60)
        return f'replied {text!r} to the seeded post; PieFed has it as a comment'


class Elk(WebDriver):
    """Elk (elk-zone/elk): Nuxt, whose server registers the app and trades the code. Sign in > server (its default is
    piefed.test, NUXT_PUBLIC_DEFAULT_SERVER) > PieFed's login and consent > back."""

    def login(self):
        page = self.page
        page.goto(self.base + '/', wait_until='networkidle')
        page.get_by_role('button', name=re.compile('sign in', re.I)).first.click()
        page.get_by_role('textbox').first.fill('piefed.test')
        page.keyboard.press('Enter')
        piefed_consent(page)
        page.wait_for_url(lambda url: url.startswith(self.base))
        holds_account(page, ALICE[0])
        return 'logged in as alice through OAuth'

    def lists(self):
        # Elk's server renders a list page it is sent to directly without the token, and its head reads the list's
        # title unguarded (pages/[[server]]/list/[list]/index.vue): opened from its lists page, it renders in the app
        page = self.page
        page.goto(f'{self.base}/lists', wait_until='domcontentloaded')   # not networkidle: Elk keeps a request open
        page.get_by_text(self.world['community']['title'], exact=True).first.click()
        expect(page.get_by_text(SEED_TITLE).first).to_be_visible()
        return 'the c/apps list shows the seeded post'

    def reply(self):
        page, text = self.page, marker('elk-web')
        self.lists()
        page.get_by_text(SEED_TITLE).first.click()
        page.get_by_role('button', name='Reply').first.click()
        page.locator('.ProseMirror[contenteditable="true"]').last.fill(text)
        # the composer's own button (components/publish/PublishWidget.vue): a thread's comments have Reply buttons too
        page.locator('button.publish-button').last.click()
        find_comment(self.world['alice'], self.world['seed']['id'], text, timeout=60)
        return f'replied {text!r} to the seeded post; PieFed has it as a comment'


DRIVERS = {'voyager-web': Voyager, 'blorp-web': Blorp, 'photon-web': Photon, 'phanpy-web': Phanpy, 'elk-web': Elk}


@pytest.mark.parametrize('name', sorted(DRIVERS), ids=sorted(DRIVERS))
def test_web_app(world, browser, baseline, name):
    app = MATRIX[name]
    pages = [new_page(browser)]
    driver = DRIVERS[name](pages[0], app['web'], world, browser=browser, pages=pages)
    try:
        steps.run(name, app, driver, version=app['image'], on_failure=lambda label: _screenshot(driver.page, name)(label))
    finally:
        for page in pages:
            page.context.close()


# --- exploration (APPS_EXPLORE=1): accessibility snapshots and screenshots of the screens a driver is written against,
# into results/explore, with each menu the screen offers opened. A tool for writing drivers: it checks nothing.
explore = pytest.mark.skipif(not os.environ.get('APPS_EXPLORE'), reason='exploration runs with APPS_EXPLORE=1')
EXPLORE = {
    'voyager-web': ['/posts/piefed.test/home', '/inbox/comment-replies', '/inbox/messages/dora@piefed.test', '/posts/piefed.test/u/gus',
                    '/search/posts/Interop', '/search/communities/apps', '/settings/blocks', '/profile',
                    '/posts/piefed.test/c/apps_join', '/posts/piefed.test/c/apps_mod'],
    'photon-web': ['/', '/inbox', '/inbox/messages', '/u/dora@piefed.test', '/search?q=Interop', '/explore/feeds',
                   '/explore/topics', '/saved', '/create/post', '/c/apps_join@piefed.test', '/c/apps_mod@piefed.test',
                   '/profile/user', '/profile/settings', '/profile/blocks/users'],
    'blorp-web': ['/home', '/inbox', '/create_post', '/communities', '/home/u/dora@piefed.test', '/home/c/apps_join@piefed.test',
                  '/home/c/apps_mod@piefed.test', '/home/s'],
}


EXPLORE['phanpy-web'] = ['/#/', '/#/notifications', '/#/piefed.test/s/{seed_sid}', '/#/search?q=dora', '/#/l',
                         '/#/piefed.test/t/interopapps', '/#/b', '/#/fh', '/#/mentions', '/#/settings']
EXPLORE['elk-web'] = ['/home', '/notifications', '/piefed.test/@dora/{seed_sid}', '/@dora@piefed.test', '/lists',
                      '/piefed.test/tags/interopapps', '/bookmarks', '/settings/profile', '/conversations',
                      '/search?q=dora']
MORE_URL = {'voyager-web': '/posts/piefed.test/c/apps_more', 'photon-web': '/c/apps_more@piefed.test',
            'blorp-web': '/home/c/apps_more@piefed.test'}


@explore
@pytest.mark.parametrize('name', sorted(EXPLORE), ids=sorted(EXPLORE))
def test_explore(world, browser, baseline, name):
    import time as _time
    from interop.apps.conftest import EVENT_TITLE, FLAIR_TITLE, GALLERY_TITLE, NSFW_TITLE, POLL_TITLE
    out = RESULTS / 'explore'
    out.mkdir(parents=True, exist_ok=True)
    app = MATRIX[name]
    page = new_page(browser)
    driver = DRIVERS[name](page, app['web'], world, browser=browser)
    driver.login()

    def snap(label):
        _time.sleep(3)
        try:
            text = page.locator('body').aria_snapshot()
        except Exception as error:
            text = f'snapshot failed: {error}'
        (out / f'{name}--{label}.yml').write_text(f'url: {page.url}\n' + text + '\n--- trouble\n' + '\n'.join(page.trouble[-40:]))
        page.screenshot(path=str(out / f'{name}--{label}.png'))
        page.trouble.clear()

    for key, title in () if name not in MORE_URL else (
            ('seed', SEED_TITLE), ('poll', POLL_TITLE), ('gallery', GALLERY_TITLE), ('event', EVENT_TITLE),
            ('nsfw', NSFW_TITLE), ('flair', FLAIR_TITLE)):
        try:
            if key == 'seed':
                driver.view()
                snap('community')
            else:
                page.goto(app['web'] + MORE_URL[name], wait_until='networkidle')
            page.get_by_text(title).first.click(timeout=15_000)
            snap(f'post-{key}')
            if key == 'seed':
                buttons = page.get_by_role('button').all()
                names = [b.get_attribute('aria-label') or b.inner_text()[:40] for b in buttons]
                (out / f'{name}--post-seed-buttons.txt').write_text('\n'.join(map(str, names)))
                for index, label in enumerate(names):
                    if label and re.search(r'more|action|menu|option|ellipsis|share', str(label), re.I):
                        try:
                            buttons[index].click(timeout=5000)
                            snap(f'menu-{index}')
                            page.keyboard.press('Escape')
                        except Exception:
                            pass
        except Exception as error:
            (out / f'{name}--post-{key}.err').write_text(str(error))
    for index, path in enumerate(EXPLORE[name]):
        path = path.format(seed_sid=status_id(world['seed']))
        try:
            page.goto(app['web'] + path, wait_until='domcontentloaded', timeout=30_000)
        except Exception as error:
            (out / f'{name}--url-{index}.err').write_text(f'{path}: {error}')
        snap(f'url-{index}')
        for label in ('More options', 'More actions', 'Open account/app settings menu'):
            more = page.get_by_role('button', name=label)
            if more.count():
                try:
                    more.last.click(timeout=5000)
                    snap(f'url-{index}-menu')
                    page.keyboard.press('Escape')
                except Exception:
                    pass
                break
    page.context.close()
