# ActivityPub documents other servers publish

Real documents from other ActivityPub implementations, for the contract tests (spec
`docs/superpowers/specs/2026-12-11-federation-interop-contracts-design.md`).

- `lemmy-0.19.22/`: Lemmy's own sample documents, copied unchanged from
  [LemmyNet/lemmy](https://github.com/LemmyNet/lemmy) tag `0.19.22`, `crates/apub/assets/lemmy/`. Lemmy is
  AGPL-3.0, like PieFed. Their hosts (`enterprise.lemmy.ml`, `ds9.lemmy.ml`) are Lemmy's test fixtures, not real
  accounts. `lemmy-0.19.22.types.json` records the type Lemmy's own tests parse each one as (`test_json::<T>`,
  `test_parse_lemmy_item::<T>`), and the one it must refuse (`objects/note.json` as a `Page`).

Only documents with no personal data are kept here: Lemmy's samples from other implementations name real people
and servers, so they are left out, and documents from other implementations are captured from the interop harness
(`interop/`, on `*.test` names), as the other fixtures in `tests/fixtures/` are.
