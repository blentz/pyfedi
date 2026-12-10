# Outbound delivery alert

Status: implemented 2026-12-10.

## Problem

When peers refuse what this instance sends, nobody is told. A refusal is written only to the ActivityPub log
(Admin → Activities, `direction=out`, `result=failure`), which nothing watches and which is pruned after about two
days. A delivery fanned out through the `piefed_notifs` service (`publish_async_posts`: votes, Announces) leaves only
a warning in that service's own log. So a whole kind of peer can refuse every delivery for days unnoticed: a
minimal actor document without `outbox` made every Lemmy server refuse everything for about 10 days, found only
when a member noticed a week without upvotes.

## Design

### Counting (`app/delivery_health.py`)

Every outbound POST, on both paths, adds one to an hourly counter in Redis: hash `delivery-counts:<YYYYMMDDHH>`,
field `<host> <status>`. The status is the peer's HTTP status code, or `timeout` or `error` when no answer came. A
delivery that was not a success also stores the peer's answer, cut to 200 characters, in `delivery-errors:<hour>`
under the same field (the last one wins). Both keys expire after 3 days. Counting is best effort: a Redis failure
never fails or slows a delivery.

- `post_request` (the Celery path) counts after it knows the outcome. A delivery it never sends (one of our own
  domains, no activity id, no URI) is not counted: no peer was asked.
- `fastapi_server.send_http_posts` (the `piefed_notifs` path) counts each POST with the same key format. It does not
  import `app` (a Flask app factory), so the format is written out there too, and a test holds the two equal.

Statuses are classed as: **accepted** (2xx), **refused** (any other answer except the next two), **busy** (429, 5xx),
**gone** (410, 418: the existing code stops sending to such a server) and **unreachable** (`timeout`, `error`).
Only refusals mean the peer read what we sent and said no; busy and unreachable are the peer's own trouble and the
send queue already retries them.

### Storing

`flask check-deliveries` moves the Redis counters into the table `delivery_count` (hour, host, status, count,
last_error; one row per hour, host and status, added to on conflict). Each Redis key is renamed before it is read,
so increments arriving meanwhile start a new key and are drained next time; none is lost or counted twice. Rows older
than 21 days are deleted, as for `error_count`.

### Rules

Over the last `WINDOW_HOURS` (6), per kind of software (`Instance.software`, lowercased) and per host. A peer's
answers are its accepted plus refused deliveries.

1. **Software:** at least `SOFTWARE_MIN_ANSWERS` (20) answers from servers running it, and at least
   `SOFTWARE_REFUSED_SHARE` (half) of them refusals. This is the shape of the Lemmy outage.
2. **Host:** at least `HOST_MIN_ANSWERS` (10) answers, every one a refusal, from a host that accepted at least one
   delivery in the 7 days before the window: a peer that used to accept and stopped. Not raised for a host whose
   software already has an open alert.

A rule that holds opens an episode (`delivery_alert`: scope such as `software:lemmy` or `host:example.social`,
opened_at, closed_at, detail) unless one is open for that scope; a scope whose rule no longer holds has its open
episode closed. One check sends at most one alert (all newly opened scopes) and one recovery note (all newly closed).

### Telling the admins

- An admin notification (the default type, so both UIs render it: a title and a link) to everyone
  `recipients_for('change instance settings')` returns, linking to Admin → Activities filtered to outbound
  failures. Title, for example: "Outbound federation: lemmy servers refused 287 of 312 deliveries in 6 h".
- When `ERRORS_TO` is set, a mail to it with the detail: each scope's counts, its most frequent refusal statuses, a
  sample of the peers' answers, the hosts involved, and the recovery runbook (`flask resend-outage`).
- A recovery note the same way when an episode closes: "Outbound federation: lemmy servers accept deliveries again".

### Running it

`check_deliveries.sh` runs `flask check-deliveries` (every 15 minutes in `docker.cron`; a deployment's own scheduler
runs it by that name). `--report` also prints the window's counts per software and the most-refused hosts, for a
person looking into an outage.

## Not in scope

- Retrying a refused delivery: the send queue retries only busy and unreachable peers, and a resend after an outage
  stays a decision (`flask resend-outage`).
- An admin page of the counts: the report and Admin → Activities cover it for now.

## Tests

`tests/test_delivery_health.py`: the status classes; counting on both paths (and that the two key formats agree);
counting never raising; the drain (rename, add on conflict, last error kept, nothing lost); pruning; each rule at
and just under its thresholds; the earlier-acceptance condition; host alerts suppressed under an open software
alert; episodes opened once, closed once; the notification, the mail (and none without `ERRORS_TO`), the recovery
note; the CLI and its report.
