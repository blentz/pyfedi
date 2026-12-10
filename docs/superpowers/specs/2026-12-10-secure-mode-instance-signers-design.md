# Secure mode: a peer server's own actor as a signer

Status: implemented 2026-12-10.

## Problem

Secure mode (`Site.require_signed_fetch`, security track S6) serves an ActivityPub GET only when it is signed by an
actor stored here, and `signed_requester_actor()` only ever finds Users and Communities. A server-wide actor (Lemmy's
site actor at `https://host/`, Mastodon's and PieFed's `/actor`) is never stored as a User (`is_user_actor`: an actor
that stands for a whole server is not an account), so a peer that signs its fetches with one is always treated as
unsigned. Lemmy signs every fetch that way. Under secure mode it therefore got the minimal actor document for our
members (it had no `outbox` until 97ba5d569, so every delivery to Lemmy failed) and a 401 for every post, comment and
collection. The security track accepted "a peer whose instance actor we have never seen gets 401 until we learn of it
some other way", but nothing ever learns of one: the way never existed.

## Design

`signed_requester_actor()` keeps its first step (a stored User or Community whose key verifies). When no stored actor
owns the keyId, it tries the keyId's server instead:

1. **Which server.** The keyId's owner (the keyId without its fragment) only when it has a server actor's shape
   (`server_actor_url`): https, no userinfo, explicit port, query or parameters, and a path of `/` (Lemmy), `/actor`
   (Mastodon, PieFed), `/i/actor` (Mbin) or `/users/<its host>` (GoToSocial). So a keyId cannot aim the fetch at
   another port or path of a server we federate with. The owner must be on a host that has an
   `Instance` row (we already federate with it), that is not gone for good, and that we federate with
   (`_federates_with`: the allowlist when it is on, else the ban list). A host we have never met gets nothing new: no
   row is created on this path.
2. **Its key.** `Instance.server_actor_id` and `Instance.server_actor_public_key` hold the server actor and its PEM once learned
   (new columns, with `server_actor_key_at`). A stored key is used only when `server_actor_id` is the keyId's owner.
3. **Learning or rotating it** goes through the inbox's own `verify_refreshing_key`: verify with the stored key; on no
   key or a failed signature, fetch once and verify again. Its gates apply: the keyId's host is the owner's host, one
   fetch per server actor URL per `KEY_REFETCH_SECONDS` (rate key `instance-signer:<actor url>`, so a refused fetch of one shape does not hold up another), and only a failure a new key could
   cure. The fetch is a signed, capped GET as our instance actor (`signed_get_capped`: SSRF guards, no redirects,
   64 KiB, 5 s). On top of that, at most `INSTANCE_SIGNER_FETCHES_PER_MINUTE` (20) such fetches run per minute across
   all servers, so a request naming many known hosts cannot turn this instance into a fetcher.
4. **What counts as a server actor.** The fetched document's `id` is the owner exactly, `is_instance_or_relay_actor()`
   holds (root path, or `preferredUsername` equal to its host, or a subscribed relay), and its `publicKey` (an object
   or a list of them) has an entry whose `id` is the keyId and whose `owner` is the document's `id`. Anything else is
   not stored and the request stays unsigned.
5. **Only under secure mode does it fetch.** With secure mode off, a stored server key still identifies the signer,
   but nothing is fetched: the no-fetch rule of the security track holds where secure mode is not asked for.
6. **What it returns.** An `InstanceSigner` (its `ap_profile_id` the server actor's id, its `instance_id`), not a User.
   Every caller reads only that: secure mode needs a non-None signer, and `audience_entitles` gives it the host rules
   any signer from that host gets (rule 3, an addressee on its host; rule 4, a follower on its host). That is the
   same trust the existing rules give an account on that server, and the server's own actor can speak for less than
   its accounts can, not more.

Verification is as strict as for a stored actor: the Date check, `GET_REQUIRED` enforced whatever
`SIG_REQUIRED_HEADERS_ENFORCE` says (`verify_refreshing_key` gains an `enforce` flag for this).

## Residual risk

The per-minute budget is shared, so anyone can spend it by sending signed GETs that name the server actors of up to
`INSTANCE_SIGNER_FETCHES_PER_MINUTE` known servers, delaying the first learning (or a rotation) of a real server
actor's key. That fails closed (the peer stays unsigned, as before this change) and is preferred to letting a request
make this instance fetch from every server it knows. A key once learned needs no fetch.

## Not changed

- An unknown *account* signer still gets nothing: accounts are learned the usual way (when they federate with us),
  never created on a GET.
- The minimal actor document stays for unsigned and unknown signers.
- Exempt routes, cache headers and the 401's form are as before.

## Tests

`tests/test_ap_security_instance_signers.py`: a Lemmy-style root actor and a Mastodon-style `/actor` learned under
secure mode and served the full actor document and a post; the stored key used later without a fetch; key rotation;
refusals for an unknown host, a gone host, a banned host, a host outside the allowlist, a document whose id, owner or
key id do not match, a non-server actor, a bad signature, an unsigned Date-less request; the per-host and global
fetch limits; no fetch with secure mode off; the `InstanceSigner` under `audience_entitles`.
