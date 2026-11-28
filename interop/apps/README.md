# Client-app harness

Drives third-party apps of the five platforms PieFed interoperates with (Mastodon, Lemmy, Pixelfed, PeerTube,
Castopod) through every feature their family has, and records which of the apps' features work against PieFed and
which of PieFed's features each app can reach. It drives the real apps, each the newest release its project publishes
when the run starts, through their own screens, against the interop stack's PieFed (`piefed.test`, built from this
tree). It is optional and local, like `interop/run.sh test`: not part of the unit suite, not wired to CI.

- `features.json`: the catalog. PieFed's user-facing features, and for each family the steps every app of it is
  driven through (Lemmy apps: sign in, open a community, search, comment, reply, vote, save, post text, links and
  images, edit and delete, join and leave, profiles, follows, inbox, messages, blocks, reports, polls, galleries,
  NSFW, events, flair, feeds, topics, moderation; and so on for the others), with the features each step reaches.
- `matrix.json`: every app, how it is installed or served, and its expected outcome at each step.
- `BEHAVIOR.md`: the behavior matrix, written from both (`python3 -m interop.apps.report`): what each app does, step
  by step, and what each app reaches of PieFed.

## Run

    interop/run_remote.sh apps          on the remote podman host (remote-gpu), which has KVM; results come back here
    interop/run_remote.sh apps -k web   pytest arguments pass through (here: the web apps only)
    interop/run.sh apps                 on this machine, if it has KVM and the memory

The run brings up the PieFed half of the stack only (Caddy, PieFed's database, Redis, web and Celery), the three web
apps and an Android emulator, then runs `interop/apps/` in the `apps-runner` container. The verdict is
`python3 -m interop.apps.matrix`, which exits 1 on any difference from `matrix.json`. A run takes about ten minutes
from cold (building the images), two or three on a warm stack. `interop/run_remote.sh` needs the remote host to answer
ssh with podman, python3 and tar; it installs podman-compose into a venv there.

Results land in `interop/apps/results/` (gitignored): one JSON per app, `summary.md` (each family's steps and apps,
for this run), `images.txt` (which build of each web app ran) and a screenshot of any step that failed
(`<app>-<step>-try1.png` for a first try, `<app>-<step>.png` for the second).

## What runs

`BEHAVIOR.md` lists every step and each app's outcome. How each app is run, and how it gets in:

| Platform | App | How | Getting in |
|---|---|---|---|
| Lemmy | Voyager, Blorp, Photon (web) | Chromium (Playwright) on the app's own image | alice's username and password |
| Lemmy | Voyager, Thunder, Summit (Android) | the newest APK on the emulator (uiautomator2) | alice's username and password |
| Lemmy | Jerboa (Android) | the newest APK on the emulator | alice's username and password (nodeinfo tells it Lemmy, ruling D3) |
| Mastodon | Mastodon, Tusky, Moshidon (Android) | the newest APK on the emulator | OAuth, PieFed's pages in a Chrome custom tab |
| Mastodon | Phanpy, Elk (web) | Chromium (Playwright) on the app's own image | OAuth, PieFed's pages in a popup or the same tab |
| Pixelfed | Pixelfed (Android) | the newest APK on the emulator (its native libraries extracted) | OAuth (Pixelfed's config path tells it Pixelfed, ruling X1) |
| Pixelfed | PixelDroid (Android) | the newest APK on the emulator | OAuth (nodeinfo tells its agent Pixelfed, ruling S6) |
| Pixelfed | Fedilab (Android) | the newest APK on the emulator | OAuth; it speaks Mastodon's API to PieFed, so it runs the Mastodon steps |
| PeerTube | NewPipe (Android) | the newest APK on the emulator | none: `tube.test` as its PeerTube instance, browsed signed out |
| PeerTube | PeerTube (Android) | the newest APK on the emulator | `tube.test` added as a platform, tess's password |
| PeerTube | P2Play (Android) | the newest APK on the emulator | `tube.test`, tess's password (it loads a login on its next start). In place of TubeLab, abandoned since 2022 (ruling H2) |
| Castopod | AntennaPod (Android) | the newest APK on the emulator | PieFed's gpodder sync with an app password (plan W4); `pod_media`'s feed by RSS address |
| Castopod | Pocket Casts, Podcast Addict | the feed itself | none: the feed is checked for what a player needs (an audio enclosure, its length and duration); the apps' other steps are untestable |

`tube.test` is a second, public domain of the same PieFed (multi-domain storefronts, seeded by
`interop/seed_piefed.py` with tess and her video community `tube`). `piefed.test` is private (R219), and an app with
no account can browse only a public domain.

Every step is confirmed on PieFed's side: whatever an app posts carries a marker unique to the app and the run, and is
looked for afterwards through PieFed's own API, and a vote, follow or block is read back the same way. The app saying it
did it is not enough.

Every run starts from a PieFed with nothing in it (`run.sh`'s `fresh_piefed`), and every test from the same state
and leaves nothing behind (owner ruling H1): once the session has made its world (dora's community `apps` with the
seeded post and a photo, tess's video and avatar, the podcast episode), `stack_state.py` snapshots PieFed's database,
Redis and media, and the `clean_state` fixture restores that snapshot before each test and again in its teardown,
checking every table matches it. On the emulator, every app installed since the session began is uninstalled after
each test, and Chrome's data and the pushed media are cleared. So no test sees what another did, and no run depends on
an earlier one. Taps that an app can swallow while it starts or while its keyboard animates are retried a bounded
number of times (`Device.tap_until`, and `hide_keyboard` waits until the keyboard has gone), and tabs are tapped as
the lowest element with that label (`Device.tap_tab`), never by a substring that a feed post could also contain.

Timing under load (2026-11-15): the web apps run before the emulator boots (`run.sh` stops the last one first), since
its load slowed their pages past their waits in full runs while they passed every step alone. An app whose step
fails is tried once more (`steps.run`): after the driver's `recover` (a failed login reinstalls the Android app, or
starts a fresh browser context); its first try's evidence is kept as `<app>-<step>-try1.*`, its result records
`retried`, and the gate prints "passed on retry" without counting a problem. adb reads whose output arrives cut short are asked
again (`android_device.retrying_reads`); a command that changes something is never run twice.

## The matrix

An app runs every step of its family (`family` in `matrix.json`, else its `platform`: Fedilab is a Pixelfed app that
speaks Mastodon's API, so it runs the Mastodon steps), in the catalog's order. Before each step the driver's `start`
puts the app on its first screen (an Android app started afresh, signed in still), so a step depends on no other
step's screens, only on what its `needs` did. `matrix.json`'s `expect` gives each step's expected outcome, or
`default` for those it does not list; a step with neither must pass. The outcomes (`matrix.py`):

- `passed`: the app did it, and PieFed has the result.
- `failed`: a known failure, with its reason, until it is fixed.
- `unsupported`: the app has the feature, but PieFed does not serve the API it uses (the driver raises
  `steps.Unsupported`): a gap to close in PieFed.
- `inapplicable`: the app has no such feature. A step that needs one is inapplicable too.
- `untestable`: the app has it, but the harness cannot drive it (a Play-only app, a feature that needs Google's push
  service); the reason says why.
- `untested`: no driver for the step yet (the runner records it for a step whose method the driver lacks).
- `blocked`: not tried, because a step it needs did not pass. Derived from the needs, never written in `expect`.

The gate fails when the catalog is malformed (a PieFed feature that no step of a family reaches and that it does not
name as `unreachable`, with a reason), when an app did not run, when a step's outcome differs from its expectation
(including a non-pass that now passes: update the expectation, and the behavior matrix with it), and when an
expectation has no reason. `tests/test_apps_matrix.py`, `tests/test_apps_steps.py` and `tests/test_apps_report.py`
check the gate, the runner, the report and the committed files in the unit suite; the last fails when `BEHAVIOR.md`
is not what `matrix.json` and `features.json` say.

## Adding an app

1. Add it to `matrix.json`: `web` (a URL served in the stack, plus its `image`), `apk` (`{"fdroid": "<package>"}`, or
   `{"github": "<owner>/<repo>", "asset": "<regex>"}`, with `"prerelease": true` to take prereleases) with its
   `package`, or `rss`. Every app is driven: a check that stops short of the app's own screens is not one.
2. For a web app, a service in `compose.interop.yaml` (profile `apps`), its name in Caddy's aliases and
   `interop/Caddyfile`, and its image in `run.sh`'s `WEB_IMAGES` and `WEB_SERVICES`.
3. For a driven app, a driver class in `test_web_apps.py` or `test_android_apps.py` (`WebDriver`, `AndroidDriver`):
   one method per step of its family, named after the step (`vote-post` is `vote_post`), each raising on failure and
   confirming the result through PieFed's API. A step the app has no such thing for is `inapplicable` in
   `matrix.json`; a step with no method yet is `untested`. Find controls by accessible name (web) or by resource id, text or content description
   (Android); a screenshot of a failing step lands in `results/`.

## The emulator, and why it is set up as it is

`android/Containerfile` and `android/boot.sh`: Android 17 (API 37) Google APIs x86_64 under KVM. Each choice answers a
failure met while building the harness:

- **Android 17, not older.** Voyager's Android build refuses a WebView older than Blink 140; the Android 13 image's is
  109 and the Android 16 image's 134. Android 17's is 145.
- **The harness CA as a system CA.** Apps ignore user CAs, so `boot.sh` (as root) lays a tmpfs copy of the system
  store, plus Caddy's root, over `/system/etc/security/cacerts`, then bind-mounts it over the conscrypt APEX's
  `cacerts` inside zygote's mount namespace, so every app started afterwards trusts it.
- **No CT log list.** From Android 17, apps targeting it enforce Certificate Transparency on certificates that chain to
  a system CA, and the harness CA's have no SCTs (Summit: `NOT_ENOUGH_SCTS`). Its switches are read-only flags; the
  documented off state is a device with no log list, so `boot.sh` deletes the downloaded one and blocks its directory.
  A real instance's publicly logged certificate needs none of this.
- **`-gpu guest`.** The emulator's host-side renderer killed the emulator: `swiftshader_indirect` segfaulted it when
  Summit drew its first frame, and `swangle_indirect` hit a deliberate trap in gfxstream's GLES decoder when Thunder
  (Flutter) did. Rendering in the guest avoids gfxstream entirely.
- **x86_64 APKs.** The image has no arm translation; `apks.py` prefers an x86_64 or universal APK.
- **Offline.** The emulator's only network is `apps-offline` (`internal: true`), where Caddy answers the harness
  names. The apps open on their default instance's live feed (lemmy.world, lemmy.zip), which reflowed under the
  harness's taps and differed every run; offline they show an error there instead (Thunder's "Unable to load" page is
  where its Account Settings link leads to the login). The runner, on both networks, fetches the APKs.
- **One adb server**, listening on every interface from the start (`adb -a`): restarting it for the network once the
  device was ready raced the old server's exit.

## Findings (first run, 2026-11-07)

Every PieFed-capable app passes all three steps, and AntennaPod lists the podcast episode; the clients exposed no
PieFed bug. The Mastodon, Pixelfed, PeerTube and Jerboa apps stop at their first call, since PieFed serves none of
their APIs: `docs/superpowers/specs/2026-11-07-mastodon-client-api-design.md` is the proposal for the Mastodon and
Pixelfed ones, with the questions for the owner. Its §7 lists two things the harness does not cover: logged-out
browsing (the harness instance is private, as a fresh site is) and iOS Mlem's reading of the `/api/v3/site` stub.

## Writing a driver: exploration

    APPS_EXPLORE=1 APPS_SURFACE=web interop/run_remote.sh apps -k explore

runs `test_explore` (web) or `test_explore_android`, which sign in with each app's driver and save, into
`results/explore`, what the screens around the seeded post offer: the accessibility tree (web) or the view hierarchy
and its clickable labels (Android), and a screenshot, with each menu the screen has opened in turn. A failed step's
evidence holds the same (`results/<app>-<step>.log` and `.xml`). Exploration checks nothing and records no result.

## Adding a step

Add it to its family in `features.json`: an `id`, a user-facing `title` and `check` (they become a deployment's help
pages: they name no host), the PieFed features it reaches and the earlier steps it `needs`. Every app of the family
then runs it: write its method in the drivers, or record `untested` for the apps whose method is still to come. Run
`python3 -m interop.apps.report` and commit `BEHAVIOR.md` with it.
