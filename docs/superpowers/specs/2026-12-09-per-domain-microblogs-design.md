# A microblogs community on each domain — design

Date: 2026-12-09. Status: approved (owner 2026-12-09).

## Why

The server has had one local `microblogs` community, the one `find_microblogging_community()` makes on the primary
domain. Every other hosted domain resolves a local name on itself (spec 2026-10-19-per-domain-identity-design.md),
so on a sister domain `microblogs` names nothing: `GET /api/alpha/community?name=microblogs` there answers 400
"unknown community", and `/c/microblogs` is a 404 (or a remote server's community of that name). A client signed in
on a sister domain cannot find where to post a note.

The owner asked for each domain to have its own microblogs community.

## Rulings (owner 2026-12-09)

| # | Ruling |
|---|---|
| PM1 | Every federating hosted domain has its own local microblogs community: name `microblogs`, `kind` `microblogs`, its own keys, its URLs on `domain_base_url(domain)`, `site_domain_id` the domain's, `instance_id` the domain's instance row, owner user 1 as the primary's. |
| PM2 | The onion (and any domain that does not federate) has none: its microblogs community is the primary domain's. |
| PM3 | A microblog a member of ours writes is filed in the community of the member's home domain. |
| PM4 | A microblog from another server (inbox, relays, boosts, a fetch through the API, discovery, ATProto ingest) is filed in the primary domain's community, as before. It is stored once, whichever domain received it first; filing it by receiving domain would depend on which delivery won. |
| PM5 | Each domain's microblogs page (`/c/microblogs`, the server views, the timelines, Live) shows its own community as the frame and lists the posts of every local microblogs community: one shared pool. The Local tab still narrows to the domain's own members. |
| PM6 | Posts already filed stay where they are. |
| PM7 | `microblogs` is reserved on every domain from now on, for communities, users and feeds. A domain that already has a local community named `microblogs` that is not a microblogs community keeps it: it gets none, its microblogs are filed in the primary's, and a warning is logged for the admin to rename it. |

## Design

- `find_microblogging_community(domain=None)`: `None` is the primary domain. A domain that does not federate is the
  primary domain (PM2). The lookup is by `kind`, `ap_id IS NULL` and `site_domain_id` (the primary's also takes a
  legacy row with no domain), not by owner or instance id 1. A missing row is created in a savepoint; a concurrent
  creation (`IntegrityError` on `ix_community_domain_lower_name`) is followed by a second lookup. A local row of that
  name of another kind is the PM7 case.
- A domain's automatic microblogs community, while it has no posts, does not make the domain "owned"
  (`local_only.domain_has_owners`), so a fresh domain can still change `federates` and be deleted; deleting the
  domain deletes it.
- Reads that meant "the microblogs community" mean any local microblogs community: the joined-server SQL, the
  timelines' public and replies listings, the Local-tab exclusion, a microblogs page's post list, the Live keys.
- A migration creates the community for every existing federating sister domain (PM7 skips and prints a clash).
  New domains get theirs on first use.

## Not changed

The primary domain's community, its actor and WebFinger documents are byte for byte what they were.
