"""Lemmy 1.0's cursor paging over PieFed's numbered pages (spec 2026-11-30-lemmy-v4-design §4). A request sends
`page_cursor` and `limit`; an answer is PagedResponse, `{items, next_page?, prev_page?}`. A cursor is a page number in
decimal: the first page has none, and anything that is not a positive number is refused as Lemmy refuses a cursor it
cannot read."""
from flask import request

MAX_LIMIT = 50   # Lemmy's fetch limit: 1 to 50


def page() -> int:
    """The page `page_cursor` names, 1 when none is given."""
    cursor = request.args.get('page_cursor') or ''
    if not cursor:
        return 1
    if not cursor.isdigit() or int(cursor) < 1:
        raise Exception('couldnt_parse_pagination_token')
    return int(cursor)


def limit(default: int | None = None) -> int | None:
    """`limit` as given (1 to 50, `invalid_fetch_limit` outside), or `default` when none is."""
    given = request.args.get('limit') or ''
    if not given:
        return default
    if not given.isdigit() or not 1 <= int(given) <= MAX_LIMIT:
        raise Exception('invalid_fetch_limit')
    return int(given)


def arguments(default_limit: int | None = None) -> dict:
    """The page and limit as alpha's handlers take them: `page`, and `limit` when one applies."""
    chosen = limit(default_limit)
    return {'page': page(), **({'limit': chosen} if chosen is not None else {})}


def paged(items: list, has_next: bool) -> dict:
    """PagedResponse: `items`, a cursor to the next page when there is one, and to the previous past the first."""
    current = page()
    answer = {'items': items}
    if has_next:
        answer['next_page'] = str(current + 1)
    if current > 1:
        answer['prev_page'] = str(current - 1)
    return answer

