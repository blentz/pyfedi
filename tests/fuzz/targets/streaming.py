"""Property checks for what a Mastodon app sends the streaming server (app/mastodon/streaming/channels.py).

* streaming_message: random text as a WebSocket message, through parse_message. No exception but Refused; an answer
  is None or (subscribe or unsubscribe, a Subscription of a known stream whose tag is lower case and non-empty and whose
  list is a positive id).
* streaming_sse: random text split into an SSE path and its tag, list and only_media, through sse_subscription. No
  exception but Refused (400 or 404); an answer is one of the operations' streams.

No database and no network.
"""
from app.mastodon.streaming.channels import MAX_LIST_ID, SSE_PATHS, STREAMS, Refused, Subscription, parse_message, \
    sse_subscription
from tests.fuzz.targets._target import Target
from tests.fuzz.targets.signatures import _fields, _text

MAX_INPUT = 4096


def _well_formed(subscription: Subscription) -> None:
    kind = STREAMS[subscription.name]
    if kind.param == 'tag':
        assert subscription.param and subscription.param == subscription.param.lower(), subscription
    elif kind.param == 'list':
        assert 0 < int(subscription.param) <= MAX_LIST_ID, subscription
    else:
        assert subscription.param is None, subscription


def check_streaming_message(data: bytes) -> None:
    try:
        answer = parse_message(_text(data[:MAX_INPUT]))
    except Refused as refused:
        assert refused.status == 400
        return
    if answer is not None:
        action, subscription = answer
        assert action in ('subscribe', 'unsubscribe')
        _well_formed(subscription)


def check_streaming_sse(data: bytes) -> None:
    path, tag, list_id, media = (_text(field) for field in _fields(data[:MAX_INPUT], 4))
    try:
        subscription = sse_subscription(path, {'tag': tag, 'list': list_id, 'only_media': media})
    except Refused as refused:
        assert refused.status in (400, 404)
        return
    assert subscription.name in set(SSE_PATHS.values()) | {'public:media'}
    _well_formed(subscription)


TARGETS = [
    Target(name='streaming_message', check=check_streaming_message, surface='streaming', budget_ms=None,
           needs_app=False),
    Target(name='streaming_sse', check=check_streaming_sse, surface='streaming', budget_ms=None, needs_app=False),
]
