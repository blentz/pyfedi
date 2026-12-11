# ActivityPub documents other servers publish

Real documents from other ActivityPub implementations, for the contract tests (spec
`docs/superpowers/specs/2026-12-11-federation-interop-contracts-design.md`).

- `lemmy-0.19.22/`: Lemmy's own sample documents, copied unchanged from
  [LemmyNet/lemmy](https://github.com/LemmyNet/lemmy) tag `0.19.22`, `crates/apub/assets/lemmy/`. Lemmy is
  AGPL-3.0, like PieFed. Their hosts (`enterprise.lemmy.ml`, `ds9.lemmy.ml`) are Lemmy's test fixtures, not real
  accounts. `lemmy-0.19.22.types.json` records the type Lemmy's own tests parse each one as (`test_json::<T>`,
  `test_parse_lemmy_item::<T>`), and the one it must refuse (`objects/note.json` as a `Page`).

- `mbin-1.11.2/`: the JSON snapshots of every activity Mbin sends, from its own tests, copied unchanged from
  [MbinOrg/mbin](https://github.com/MbinOrg/mbin) tag `v1.11.2` (commit `be5e1710`),
  `tests/Unit/ActivityPub/Outbox/JsonSnapshots/`. Mbin is AGPL-3.0. Their host (`kbin.test`) and names are Mbin's
  test fixtures. Mbin's snapshot driver (`tests/ActivityPubJsonDriver.php`) scrubs every `id`, `inReplyTo`, a
  Note's `url`, a string `object`, `published`, `updated` and `publicKey`; the tests that read them fill these back
  in.

- `mastodon-4.5.19.recorded.json`, `peertube-8.3.1.recorded.json`: what a real Mastodon 4.5.19 and PeerTube 8.3.1
  sent PieFed's inbox in the interop harness, recorded by `interop/capture_peer_activities.py` (each step: the
  documents PieFed logged for it, in order, with the outcome it gave them there), and the actor documents involved,
  fetched from the harness afterwards. Every host is the harness's (`mastodon.test`, `peertube.test`,
  `piefed.test`) and every account a seeded harness account (`bob`, `carol`, `alice`).

Only documents with no personal data are kept here: Lemmy's samples from other implementations name real people
and servers, so they are left out, and documents from other implementations are captured from the interop harness
(`interop/`, on `*.test` names), as the other fixtures in `tests/fixtures/` are.
