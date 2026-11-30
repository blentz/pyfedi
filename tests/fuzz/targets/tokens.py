"""Property check for modern UI token sets (app/tokens; modern UI spec §5.2; plan P0 task 6).

A token set is JSON from whoever owns a domain, community or profile, so every byte of it is hostile.

* token_set: random bytes as a submitted set. Loading never raises; a set that loads parses with no failures, every
  colour pair meets its WCAG threshold in both schemes, and the compiled stylesheet holds only lines of the shape the
  compiler writes: custom properties with hex colours, numbers, px lengths and the fixed font stacks. No byte of the
  input reaches it.

No app context, no database.
"""
import re

from app.tokens import load
from app.tokens.compile import compile_css
from app.tokens.schema import FONTS, PAIRS, SCHEMES
from app.tokens.validate import parse, ratio
from tests.fuzz.targets._target import Target

MAX_INPUT = 64 * 1024 + 16
_VALUE = r'(?:#[0-9a-f]{6}|-?[0-9]+(?:\.[0-9]+)?(?:px)?|' + '|'.join(re.escape(stack) for stack in FONTS.values()) + ')'
LINE = re.compile(r'^(?:@layer tokens\.(?:default|domain|context|user) \{|\s*:root \{|\s*--m-[a-z0-9-]+: ' + _VALUE +
                  r';|\s*\}|  @media \(prefers-color-scheme: dark\) \{|    :root:not\(\[data-scheme="light"\]\) \{|'
                  r'  :root\[data-scheme="dark"\] \{)$')


def check_token_set(data: bytes) -> None:
    loaded, failures = load(data[:MAX_INPUT])
    if loaded is None:
        assert failures
        return
    tokens, failures = parse(loaded)
    assert tokens is not None and failures == []
    if tokens.colors:
        for scheme in SCHEMES:
            for foreground, background, minimum in PAIRS:
                assert ratio(tokens.colors[foreground][scheme], tokens.colors[background][scheme]) >= minimum
    for layer in ('domain', 'context', 'user'):
        for line in compile_css(tokens, layer).splitlines():
            assert LINE.match(line), line


TARGETS = [
    Target(name='token_set', check=check_token_set, surface='tokens', budget_ms=None, needs_app=False),
]
